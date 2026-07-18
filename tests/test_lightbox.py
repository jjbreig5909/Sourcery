from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from sourcery.web import create_app


class LightboxRepository:
    def __init__(self, raw_dir, pages=None):
        self.raw_dir = Path(raw_dir)
        self.pages = pages or {}

    def get_page(self, page_id):
        if page_id in self.pages:
            return self.pages[page_id]
        if page_id != "page_fixture":
            return None
        return self._native_page()

    @staticmethod
    def _native_page():
        return {
            "id": "page_fixture",
            "case_id": "case_fixture",
            "document_id": "doc_fixture",
            "document_title": "Monetary Policy Report — July 2024",
            "page_number": 2,
            "source_label": "1",
            "text": "Housing services inflation remained elevated.",
            "search_text_source": "native",
            "quality_status": "native_searchable",
            "extraction_status": "native_searchable",
            "ocr_confidence": None,
            "quality_signals": {"profile": "quality-v1"},
            "warning_codes": [],
            "previous_page_id": "page_previous",
            "next_page_id": "page_next",
            "asset_sha256": "a" * 64,
            "asset_url": "http://testserver/assets/" + "a" * 64,
            "lightbox_url": "http://testserver/lightbox/pages/page_fixture",
            "source_url": "https://www.federalreserve.gov/example.pdf",
            "acquired_at": "2026-07-17T20:00:00+00:00",
            "processing": [{"tool": "pypdf", "version": "6.14.2", "outcome": "succeeded", "warnings": []}],
        }

    def get_asset(self, sha256):
        if sha256 != "a" * 64:
            return None
        return {"sha256": sha256, "storage_path": "fixture.pdf", "media_type": "application/pdf"}


@pytest.fixture
def ocr_page():
    return SimpleNamespace(
        id="page_ocr",
        asset_sha256="a" * 64,
        page_number=2,
        data={
            **LightboxRepository._native_page(),
            "id": "page_ocr",
            "text": "Derived OCR evidence about the frontier.",
            "search_text_source": "ocr",
            "quality_status": "ocr_searchable",
            "extraction_status": "ocr_searchable",
            "ocr_confidence": 91.1,
            "quality_signals": {"profile": "quality-v1"},
            "processing": [{
                "tool": "tesseract",
                "version": "5.5.0",
                "outcome": "succeeded",
                "configuration": {"profile_hash": "ocr-profile-fixture", "language": "eng", "render_dpi": 300},
                "metrics": {"confidence": 91.1},
                "artifacts": {"relative_path": "ocr/fixture"},
            }],
            "current_processing": [{
                "tool": "tesseract",
                "version": "5.6.0",
                "outcome": "failed",
                "configuration": {"profile_hash": "failed-reprocess-profile"},
                "metrics": {},
                "artifacts": {"relative_path": "ocr/fixture-reprocess"},
            }],
            "warning_codes": ["ocr_timeout"],
        },
    )


@pytest.fixture
def quarantined_page():
    return SimpleNamespace(
        id="page_quarantined",
        asset_sha256="a" * 64,
        page_number=2,
        data={
            **LightboxRepository._native_page(),
            "id": "page_quarantined",
            "text": "",
            "search_text_source": "none",
            "quality_status": "ocr_quarantined",
            "extraction_status": "ocr_quarantined",
            "ocr_confidence": 74.9,
            "quality_signals": {"profile": "ocr-v1"},
            "warning_codes": ["ocr_low_confidence"],
            "processing": [{"tool": "tesseract", "version": "5.5.0", "outcome": "succeeded", "warnings": ["ocr_low_confidence"]}],
        },
    )


@pytest.fixture
def client(tmp_path, ocr_page, quarantined_page):
    (tmp_path / "fixture.pdf").write_bytes(b"%PDF-fixture")
    repository = LightboxRepository(
        tmp_path,
        pages={
            ocr_page.id: ocr_page.data,
            quarantined_page.id: quarantined_page.data,
        },
    )
    client = TestClient(create_app(repository, raw_dir=tmp_path))
    client.app.state.repository = repository
    return client


def test_lightbox_opens_exact_original_page_with_text_and_receipts(tmp_path):
    (tmp_path / "fixture.pdf").write_bytes(b"%PDF-fixture")
    client = TestClient(create_app(LightboxRepository(tmp_path), raw_dir=tmp_path))

    response = client.get("/lightbox/pages/page_fixture?q=housing")

    assert response.status_code == 200
    assert f'/assets/{"a" * 64}#page=2' in response.text
    assert "<mark>Housing</mark> services inflation remained elevated." in response.text
    assert "Monetary Policy Report — July 2024" in response.text
    assert "Native PDF text" in response.text
    assert "pypdf 6.14.2" in response.text
    assert "https://www.federalreserve.gov/example.pdf" in response.text
    assert "a" * 64 in response.text
    assert 'data-pin-page="page_fixture"' in response.text
    assert 'data-case-id="case_fixture"' in response.text
    assert "Pin to Corkboard" in response.text
    assert '/static/lightbox-pin.js' in response.text


def test_lightbox_labels_ocr_without_modifying_original_url(client, ocr_page):
    response = client.get(f"/lightbox/pages/{ocr_page.id}")

    assert response.status_code == 200
    assert "OCR-derived text" in response.text
    assert "91.1%" in response.text
    assert "ocr_searchable" in response.text
    assert "ocr-profile-fixture" in response.text
    assert "language eng" in response.text
    assert "tesseract 5.5.0" in response.text
    assert "Latest OCR attempt" in response.text
    assert "failed-reprocess-profile" in response.text
    assert "Latest attempt warning codes" in response.text
    assert f'/assets/{ocr_page.asset_sha256}#page={ocr_page.page_number}' in response.text


def test_lightbox_warns_when_ocr_is_quarantined(client, quarantined_page):
    response = client.get(f"/lightbox/pages/{quarantined_page.id}")

    assert "No searchable text" in response.text
    assert "Not included in normal search" in response.text
    assert "ocr_low_confidence" in response.text
    assert 'role="status"' in response.text


def test_lightbox_renders_a_minimal_legacy_page_without_ocr_receipt_keys(client, ocr_page):
    legacy_page = {
        **ocr_page.data,
        "id": "page_legacy",
        "text": "Legacy native evidence.",
    }
    for key in ("search_text_source", "quality_status", "quality_signals", "processing", "current_processing", "ocr_confidence", "warning_codes"):
        legacy_page.pop(key, None)
    client.app.state.repository.pages[legacy_page["id"]] = legacy_page

    response = client.get(f"/lightbox/pages/{legacy_page['id']}")

    assert response.status_code == 200
    assert "No searchable text" in response.text
    assert "Not recorded" in response.text
    assert "Warning codes" in response.text


def test_lightbox_renders_zero_ocr_confidence(client, ocr_page):
    zero_confidence_page = {**ocr_page.data, "id": "page_zero_confidence", "ocr_confidence": 0.0}
    client.app.state.repository.pages[zero_confidence_page["id"]] = zero_confidence_page

    response = client.get(f"/lightbox/pages/{zero_confidence_page['id']}")

    assert response.status_code == 200
    assert "0.0%" in response.text


@pytest.mark.parametrize("status", ["ocr_pending", "ocr_failed"])
def test_lightbox_explains_when_text_is_not_searchable(client, quarantined_page, status):
    page = {**quarantined_page.data, "id": f"page_{status}", "quality_status": status, "extraction_status": status}
    client.app.state.repository.pages[page["id"]] = page

    response = client.get(f"/lightbox/pages/{page['id']}")

    assert response.status_code == 200
    assert "No searchable text" in response.text
    assert "Not included in normal search" in response.text
    assert 'role="status"' in response.text


def test_asset_route_only_serves_database_known_originals(tmp_path):
    (tmp_path / "fixture.pdf").write_bytes(b"%PDF-fixture")
    client = TestClient(create_app(LightboxRepository(tmp_path), raw_dir=tmp_path))

    known = client.get("/assets/" + "a" * 64)
    unknown = client.get("/assets/" + "b" * 64)

    assert known.status_code == 200
    assert known.content == b"%PDF-fixture"
    assert unknown.status_code == 404


def test_lightbox_pin_starts_inside_the_visible_board():
    script = (Path(__file__).parents[1] / "src/sourcery/static/lightbox-pin.js").read_text()

    assert "JSON.stringify({ page_id: pageId, x: 20, y: 36 })" in script
