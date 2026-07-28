from sourcery.ids import new_id
from sourcery.models import Asset, Capture, Document, Page
from sourcery.repository import Repository


def test_coverage_categories_reconcile_exactly(database):
    repository = Repository(database)
    case = repository.create_case(
        name="OCR coverage fixture",
        purpose="Account for every page state exactly once.",
        research_questions=[],
        source_policy={},
    )
    source = repository.create_source(
        case_id=case["id"],
        name="OCR coverage source",
        publisher="Test publisher",
        source_page_url="https://example.test/coverage",
    )
    statuses = (
        "unclassified",
        "native_searchable",
        "ocr_searchable",
        "ocr_pending",
        "ocr_quarantined",
        "ocr_failed",
        "blank",
    )
    with database.session() as session:
        asset = Asset(
            sha256="c" * 64,
            byte_size=1,
            media_type="application/pdf",
            storage_path="sha256/cc/dd/coverage.pdf",
        )
        capture = Capture(
            id=new_id("cap"),
            case_id=case["id"],
            source_id=source["id"],
            url="https://example.test/coverage.pdf",
            collector="test",
            outcome="succeeded",
        )
        document = Document(
            id=new_id("doc"),
            case_id=case["id"],
            source_id=source["id"],
            capture_id=capture.id,
            asset_sha256=asset.sha256,
            title="OCR coverage fixture",
            status="processed",
            page_count=len(statuses),
        )
        pages = [
            Page(
                id=new_id("page"),
                document_id=document.id,
                page_number=number,
                source_label=str(number),
                text="searchable" if status.endswith("searchable") else "",
                search_text_source="ocr" if status == "ocr_searchable" else "native" if status == "native_searchable" else "none",
                quality_status=status,
                char_count=10 if status.endswith("searchable") else 0,
            )
            for number, status in enumerate(statuses, start=1)
        ]
        session.add_all((asset, capture, document, *pages))

    coverage = repository.get_case_coverage(case["id"])

    categories = sum(coverage[key] for key in (
        "unclassified_pages", "native_searchable_pages", "ocr_searchable_pages",
        "pending_ocr_pages", "quarantined_ocr_pages", "failed_ocr_pages", "blank_pages",
    ))
    assert categories == coverage["known_pages"] == 7
    assert coverage["searchable_pages"] == (
        coverage["native_searchable_pages"] + coverage["ocr_searchable_pages"]
    ) == 2
    assert coverage["unsearchable_pages"] == 5
