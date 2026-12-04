"""Factory: choose the Document class by file extension. New formats are registered, not hard-coded."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from smart_docs.document import Document, ImageDocument, TextDocument
from smart_docs.ocr import OcrEngine, TesseractAdapter

Creator = Callable[[Path], Document]

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff")


class DocumentFactory:
    """.txt/.md -> TextDocument; .png/.jpg/.jpeg/.tif/.tiff -> ImageDocument with the factory's OCR
    (TesseractAdapter if none is given); anything else -> ValueError.

    The mapping is a registry (extension -> creator), not an if/elif chain.
    """

    def __init__(self, ocr: OcrEngine | None = None):
        self.ocr = ocr if ocr is not None else TesseractAdapter()
        self._creators: dict[str, Creator] = {}
        self.register(".txt", TextDocument)
        self.register(".md", TextDocument)
        for extension in IMAGE_EXTENSIONS:
            self.register(extension, self._make_image)

    def _make_image(self, path: Path) -> Document:
        return ImageDocument(path, self.ocr)

    def register(self, extension: str, creator: Creator) -> None:
        self._creators[extension.lower()] = creator

    def create(self, path: str | Path) -> Document:
        path = Path(path)
        creator = self._creators.get(path.suffix.lower())
        if creator is None:
            raise ValueError(f"unsupported file type: {path.suffix or path.name!r}")
        return creator(path)
