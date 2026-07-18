from pathlib import Path

from fastapi.testclient import TestClient

from sourcery.web import create_app


class LightboxRepository:
    def __init__(self, raw_dir):
        self.raw_dir = Path(raw_dir)

    def get_page(self, page_id):
        if page_id != "page_fixture":
            return None
        return {
            "id": page_id,
            "case_id": "case_fixture",
            "document_id": "doc_fixture",
            "document_title": "Monetary Policy Report — July 2024",
            "page_number": 2,
            "source_label": "1",
            "text": "Housing services inflation remained elevated.",
            "quality_status": "native_searchable",
            "extraction_status": "native_searchable",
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


def test_lightbox_opens_exact_original_page_with_text_and_receipts(tmp_path):
    (tmp_path / "fixture.pdf").write_bytes(b"%PDF-fixture")
    client = TestClient(create_app(LightboxRepository(tmp_path), raw_dir=tmp_path))

    response = client.get("/lightbox/pages/page_fixture?q=housing")

    assert response.status_code == 200
    assert f'/assets/{"a" * 64}#page=2' in response.text
    assert "<mark>Housing</mark> services inflation remained elevated." in response.text
    assert "Monetary Policy Report — July 2024" in response.text
    assert "pypdf 6.14.2" in response.text
    assert "https://www.federalreserve.gov/example.pdf" in response.text
    assert "a" * 64 in response.text
    assert 'data-pin-page="page_fixture"' in response.text
    assert 'data-case-id="case_fixture"' in response.text
    assert "Pin to Corkboard" in response.text
    assert '/static/lightbox-pin.js' in response.text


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
