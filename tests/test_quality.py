from pathlib import Path

import pymupdf as fitz

from sourcery.quality import PageQualityClassifier, QualityProfile


def _pdf(path: Path, *, text: str = "", rasterize: bool = False) -> Path:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    if text:
        page.insert_textbox(fitz.Rect(72, 72, 540, 720), text, fontsize=12)
    if rasterize:
        pix = page.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
        raster = fitz.open()
        target = raster.new_page(width=612, height=792)
        target.insert_image(target.rect, stream=pix.tobytes("png"))
        raster.save(path)
    else:
        doc.save(path)
    return path


def test_classifies_born_digital_text(tmp_path):
    path = _pdf(tmp_path / "native.pdf", text="Native evidence " * 20)
    result = PageQualityClassifier().classify(path, 1, "Native evidence " * 20)
    assert result.status == "native_searchable"
    assert result.reason == "native_text_sufficient"


def test_classifies_full_page_scan_even_with_embedded_text(tmp_path):
    path = _pdf(tmp_path / "scan.pdf", text="Scanned evidence " * 20, rasterize=True)
    result = PageQualityClassifier().classify(path, 1, "bad embedded OCR " * 20)
    assert result.status == "ocr_pending"
    assert result.reason == "suspect_embedded_text"
    assert result.signals["largest_image_coverage"] >= 0.80


def test_classifies_empty_white_page_as_blank(tmp_path):
    path = _pdf(tmp_path / "blank.pdf")
    result = PageQualityClassifier().classify(path, 1, "")
    assert result.status == "blank"
    assert result.signals["ink_ratio"] < 0.001


def test_profile_hash_changes_with_threshold():
    first = QualityProfile()
    second = QualityProfile(min_native_characters=41)
    assert first.profile_hash != second.profile_hash
