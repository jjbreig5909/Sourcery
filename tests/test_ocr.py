import subprocess
from pathlib import Path

import pymupdf as fitz
import pytest

import sourcery.ocr as ocr
from sourcery.ocr import (
    TSV_HEADER,
    OcrEngineError,
    OcrProfile,
    OcrRunner,
    classify_ocr_text,
    parse_tesseract_tsv,
)


def _pdf(path: Path, text: str = "") -> Path:
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    if text:
        page.insert_textbox(fitz.Rect(72, 72, 540, 720), text, fontsize=24)
    document.save(path)
    return path


def test_tsv_confidence_is_character_weighted():
    tsv = (
        TSV_HEADER
        + "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t90\tlongword\n"
        + "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t10\tx\n"
    )

    result = parse_tesseract_tsv(tsv)

    assert result.confidence == 81.1
    assert result.text == "longword x"
    assert result.word_count == 2


def test_tsv_reconstructs_lines_in_word_order_and_excludes_invalid_tokens():
    tsv = (
        TSV_HEADER
        + "5\t1\t1\t1\t1\t2\t0\t0\t10\t10\t70\tsecond\n"
        + "5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t80\tfirst\n"
        + "5\t1\t1\t1\t2\t1\t0\t0\t10\t10\t-1\tignored\n"
        + "5\t1\t1\t1\t2\t2\t0\t0\t10\t10\t90\tthird\n"
        + "5\t1\t1\t1\t3\t1\t0\t0\t10\t10\t90\t \n"
    )

    result = parse_tesseract_tsv(tsv)

    assert result.text == "first second\nthird"
    assert result.confidence == 79.4
    assert result.word_count == 3


def test_tsv_requires_the_exact_tesseract_header():
    with pytest.raises(ValueError, match="header"):
        parse_tesseract_tsv("wrong\theader\n")


def test_low_confidence_text_is_quarantined():
    result = classify_ocr_text("readable words exist across this scanned archival page", 74.9, 8)

    assert result == "ocr_quarantined"


def test_no_machine_readable_text_is_blank():
    assert classify_ocr_text("seal", 60.0, 1) == "blank"


def test_timeout_becomes_a_bounded_engine_error(tmp_path, monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command == ["tesseract", "--version"]:
            return subprocess.CompletedProcess(command, 0, "tesseract 5.3.0\n", "")
        raise subprocess.TimeoutExpired(command, kwargs["timeout"])

    monkeypatch.setattr(ocr.subprocess, "run", fake_run)
    runner = OcrRunner(OcrProfile(timeout_seconds=7))

    with pytest.raises(OcrEngineError, match="OCR exceeded 7s") as error:
        runner.run(_pdf(tmp_path / "page.pdf", "OCR timeout fixture"), 1)

    assert error.value.code == "ocr_timeout"
    assert calls[1][0] == "tesseract"


def test_nonzero_exit_becomes_engine_error(tmp_path, monkeypatch):
    def fake_run(command, **kwargs):
        if command == ["tesseract", "--version"]:
            return subprocess.CompletedProcess(command, 0, "tesseract 5.3.0\n", "")
        return subprocess.CompletedProcess(command, 1, "", "language data unavailable")

    monkeypatch.setattr(ocr.subprocess, "run", fake_run)
    runner = OcrRunner()

    with pytest.raises(OcrEngineError, match="language data unavailable") as error:
        runner.run(_pdf(tmp_path / "page.pdf", "OCR error fixture"), 1)

    assert error.value.code == "ocr_engine_error"


def test_real_tesseract_reads_a_rendered_pdf_page(tmp_path):
    result = OcrRunner().run(
        _pdf(tmp_path / "page.pdf", "SOURCERY OCR ARCHIVAL EVIDENCE " * 3),
        1,
    )

    assert result.engine == "tesseract"
    assert result.engine_version.startswith("5.")
    assert "SOURCERY" in result.text
    assert result.status == "ocr_searchable"
