from io import BytesIO

import pytest
from pypdf import PdfWriter

from src.recruitai.candidate.resume_parser import extract_pdf, skill_evidence
from src.recruitai.candidate.repository import CandidateRepository
from src.recruitai.candidate.resume_repository import ResumeRepository
from src.recruitai.candidate.service import CandidateService
from src.recruitai.infrastructure.storage.file_storage import LocalFileStorage
from src.recruitai.shared.exceptions import ValidationFailure


def make_pdf(text: str) -> bytes:
    lines = text.splitlines() or [""]
    commands = ["BT /F1 12 Tf 72 720 Td"]
    for index, line in enumerate(lines):
        if index:
            commands.append("0 -16 Td")
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        commands.append(f"({escaped}) Tj")
    commands.append("ET")
    stream = " ".join(commands).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode())
    return bytes(pdf)


def test_rejects_non_pdf_and_empty_scanned_pdf():
    with pytest.raises(ValidationFailure):
        extract_pdf(b"not a pdf")
    with pytest.raises(ValidationFailure):
        extract_pdf(make_pdf(""))


def test_extraction_records_page_and_source_evidence():
    document = extract_pdf(make_pdf("Experience\nBuilt a Python API with PostgreSQL"))
    evidence = skill_evidence(document)
    assert {item[0] for item in evidence} == {"python", "postgresql"}
    assert all(item[2] == 1 and item[3] == "DEMONSTRATED" for item in evidence)


def test_resume_ingestion_is_content_addressed_and_persisted(database, tmp_path):
    database.execute("INSERT INTO users(id,email,role,created_at) VALUES('candidate','candidate@example.org','candidate','now')")
    service = CandidateService(
        CandidateRepository(database), ResumeRepository(database), LocalFileStorage(tmp_path / "resumes", 1_000_000)
    )
    pdf = make_pdf("Skills\nPython, SQL\nExperience\nDeveloped a Python reporting tool")
    profile, resume_id, created = service.ingest_resume(
        user_id="candidate", display_name="Example Person", filename="resume.pdf", content=pdf
    )
    _, same_resume_id, duplicate = service.ingest_resume(
        user_id="candidate", display_name="Example Person", filename="renamed.pdf", content=pdf
    )
    assert created and not duplicate and resume_id == same_resume_id
    assert profile.skills
    assert database.scalar("SELECT COUNT(*) FROM resumes") == 1
    assert database.scalar("SELECT COUNT(*) FROM resume_evidence") >= 1


def test_blank_profile_name_falls_back_to_upload_filename(database, tmp_path):
    database.execute("INSERT INTO users(id,email,role,created_at) VALUES('candidate','candidate@example.org','candidate','now')")
    service = CandidateService(
        CandidateRepository(database), ResumeRepository(database), LocalFileStorage(tmp_path / "resumes", 1_000_000)
    )
    profile, _, _ = service.ingest_resume(
        user_id="candidate", display_name="  ", filename="sanjay_resume.pdf",
        content=make_pdf("Skills\nPython\nExperience\nBuilt web applications"),
    )
    assert profile.display_name == "Sanjay"


def test_storage_rejects_wrong_extension(database, tmp_path):
    storage = LocalFileStorage(tmp_path, 1000)
    with pytest.raises(ValidationFailure):
        storage.save_pdf("resume.txt", b"%PDF-1.7")
