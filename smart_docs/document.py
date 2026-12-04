"""Documents and the GoF Decorator pattern over them."""

from __future__ import annotations

import sqlite3
import time
from abc import ABC, abstractmethod
from pathlib import Path

from smart_docs.ocr import OcrEngine


class Document(ABC):
    @property
    @abstractmethod
    def key(self) -> str:
        """A string that identifies this document's content (used as the cache key)."""

    @abstractmethod
    def parse(self) -> str:
        """Return the text of the document."""


class FileDocument(Document, ABC):
    def __init__(self, path: str | Path):
        self.path = Path(path)

    @property
    def key(self) -> str:
        stat = self.path.stat()
        return f"{self.path.resolve()}:{stat.st_mtime_ns}:{stat.st_size}"


class TextDocument(FileDocument):
    def parse(self) -> str:
        return self.path.read_text(encoding="utf-8").strip()


class ImageDocument(FileDocument):
    """An image whose text is read by OCR (slow: this is what the decorators are for)."""

    def __init__(self, path: str | Path, ocr: OcrEngine):
        super().__init__(path)
        self.ocr = ocr

    def parse(self) -> str:
        return self.ocr.extract_text(self.path)


class DocumentDecorator(Document):
    """Base decorator: forwards everything to the wrapped document."""

    def __init__(self, document: Document):
        self.document = document

    @property
    def key(self) -> str:
        return self.document.key

    def parse(self) -> str:
        return self.document.parse()


class TimedDocument(DocumentDecorator):
    """Measures how long parse() takes; keeps it in ``last_duration`` (seconds, None before the first call)."""

    def __init__(self, document: Document):
        super().__init__(document)
        self.last_duration: float | None = None

    def parse(self) -> str:
        start = time.perf_counter()
        try:
            return super().parse()
        finally:
            self.last_duration = time.perf_counter() - start


class SqliteCache:
    """A key -> text cache in SQLite (":memory:" by default, or a file that survives restarts)."""

    def __init__(self, path: str | Path = ":memory:"):
        self._conn = sqlite3.connect(str(path))
        self._conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, text TEXT NOT NULL)")
        self._conn.commit()

    def get(self, key: str) -> str | None:
        row = self._conn.execute("SELECT text FROM cache WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def put(self, key: str, text: str) -> None:
        self._conn.execute("INSERT OR REPLACE INTO cache (key, text) VALUES (?, ?)", (key, text))
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()


class CachedDocument(DocumentDecorator):
    """Looks in the cache first (by ``key``); parses and stores only on a miss.

    After parse(), ``hit`` is True if the text came from the cache, False if it was parsed.
    """

    def __init__(self, document: Document, cache: SqliteCache):
        super().__init__(document)
        self.cache = cache
        self.hit = False

    def parse(self) -> str:
        key = self.key
        text = self.cache.get(key)
        if text is not None:
            self.hit = True
            return text
        text = self.document.parse()
        self.cache.put(key, text)
        self.hit = False
        return text
