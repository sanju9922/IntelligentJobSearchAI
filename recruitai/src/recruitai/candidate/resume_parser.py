"""Local PDF text extraction and conservative evidence-based profile parsing."""

from __future__ import annotations

import re
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.recruitai.shared.exceptions import ValidationFailure

MAX_PDF_PAGES = 40
MAX_TEXT_CHARACTERS = 200_000
HEADINGS = {
    "education": "education",
    "academic background": "education",
    "work experience": "experience",
    "professional experience": "experience",
    "experience": "experience",
    "employment": "experience",
    "internships": "experience",
    "projects": "projects",
    "personal projects": "projects",
    "technical skills": "skills",
    "skills": "skills",
    "certifications": "certifications",
    "certificates": "certifications",
    "achievements": "achievements",
}
SKILL_ALIASES = {
    "python": "python", "java": "java", "javascript": "javascript", "typescript": "typescript",
    "sql": "sql", "postgresql": "postgresql", "postgres": "postgresql", "mysql": "mysql",
    "react": "react", "node.js": "node.js", "nodejs": "node.js", "fastapi": "fastapi",
    "django": "django", "flask": "flask", "aws": "aws", "azure": "azure", "gcp": "gcp",
    "docker": "docker", "kubernetes": "kubernetes", "k8s": "kubernetes", "git": "git",
    "pandas": "pandas", "numpy": "numpy", "machine learning": "machine learning", "excel": "excel",
}
ACTION_WORDS = re.compile(r"\b(built|developed|designed|implemented|led|created|delivered|maintained|automated|analyzed|managed|deployed|improved)\b", re.I)


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    page_number: int
    text: str


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    pages: tuple[ExtractedPage, ...]

    @property
    def text(self) -> str:
        return "\n".join(page.text for page in self.pages)


def extract_pdf(content: bytes) -> ParsedDocument:
    if not content.startswith(b"%PDF-"):
        raise ValidationFailure("The uploaded file is not a PDF")
    try:
        reader = PdfReader(BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise ValidationFailure("Password-protected PDFs are not supported")
        if not reader.pages or len(reader.pages) > MAX_PDF_PAGES:
            raise ValidationFailure(f"PDF must contain between 1 and {MAX_PDF_PAGES} pages")
        pages: list[ExtractedPage] = []
        total = 0
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            total += len(text)
            if total > MAX_TEXT_CHARACTERS:
                raise ValidationFailure("Extracted PDF text is too large to process")
            pages.append(ExtractedPage(index, text))
    except ValidationFailure:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise ValidationFailure("The PDF is damaged or could not be read") from exc
    if not any(page.text for page in pages):
        raise ValidationFailure("No selectable text was found. Scanned-image PDFs need OCR before import.")
    return ParsedDocument(tuple(pages))


def section_lines(document: ParsedDocument) -> dict[str, list[tuple[int, str]]]:
    sections: dict[str, list[tuple[int, str]]] = {name: [] for name in set(HEADINGS.values())}
    current = "other"
    for page in document.pages:
        for raw_line in page.text.splitlines():
            line = raw_line.strip(" •\t-–")
            if not line:
                continue
            heading = re.sub(r"[:\s]+$", "", line).lower()
            if heading in HEADINGS:
                current = HEADINGS[heading]
            elif current in sections:
                sections[current].append((page.page_number, line))
    return sections


def skill_evidence(document: ParsedDocument) -> list[tuple[str, str, int, str]]:
    found: dict[str, tuple[str, int, str]] = {}
    for page in document.pages:
        for line in page.text.splitlines():
            normalized_line = line.lower()
            for alias, canonical in SKILL_ALIASES.items():
                if re.search(rf"(?<![\w+#.]){re.escape(alias)}(?![\w+#.])", normalized_line):
                    level = "DEMONSTRATED" if ACTION_WORDS.search(line) else "MENTIONED"
                    if canonical not in found or level == "DEMONSTRATED":
                        found[canonical] = (alias, page.page_number, level)
    return [(canonical, original, page, level) for canonical, (original, page, level) in sorted(found.items())]
