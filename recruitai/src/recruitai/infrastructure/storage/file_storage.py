"""Private, content-addressed local storage for validated PDF files."""

from __future__ import annotations

import hashlib
from pathlib import Path

from src.recruitai.shared.exceptions import ValidationFailure


class LocalFileStorage:
    def __init__(self, root: Path, max_bytes: int) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def save_pdf(self, filename: str, content: bytes) -> tuple[str, str]:
        if not filename.lower().endswith(".pdf") or not content.startswith(b"%PDF-"):
            raise ValidationFailure("Upload must be a valid PDF file")
        if not content or len(content) > self.max_bytes:
            raise ValidationFailure(f"PDF must be smaller than {self.max_bytes // (1024 * 1024)} MB")
        digest = hashlib.sha256(content).hexdigest()
        target = (self.root / f"{digest}.pdf").resolve()
        if self.root not in target.parents:
            raise ValidationFailure("Unsafe storage path")
        if not target.exists():
            target.write_bytes(content)
        return digest, str(target)
