import pytest

from sourcery.case_compounds import (
    compare_document_pages,
    compute_source_independence,
    normalize_entity_alias,
    normalize_entity_name,
    order_timeline_results,
)


def test_entity_name_and_alias_normalization_is_conservative():
    assert normalize_entity_name("  Dr.\u00a0A\u0301NGEL  ") == "dr. ángel"
    assert normalize_entity_alias("Dr.  ÁNGEL") == "dr. ángel"
    assert normalize_entity_name("A/B") != normalize_entity_name("A B")


@pytest.mark.parametrize("value", ["", " \t", 42, "x" * 301])
def test_entity_normalization_rejects_unusable_values(value):
    with pytest.raises((TypeError, ValueError)):
        normalize_entity_name(value)


def test_document_comparison_reports_observed_page_differences_and_sources():
    comparison = compare_document_pages(
        [
            {"page_number": 1, "text": "native text", "search_text_source": "native"},
            {"page_number": 2, "text": "old scan", "search_text_source": "ocr"},
            {"page_number": 4, "text": "removed", "search_text_source": "native"},
        ],
        [
            {"page_number": 1, "text": "native text", "search_text_source": "native"},
            {"page_number": 2, "text": "new scan", "search_text_source": "ocr"},
            {"page_number": 3, "text": "added", "search_text_source": "native"},
        ],
        max_changes=3,
    )

    assert comparison["change_count"] == 3
    assert comparison["additions"] == [
        {
            "page_number": 3,
            "text_sha256": "279b8a60f444fa8b6275687ce7e44363d97f72f88e4a3285baf0d9ed812e4061",
            "search_text_source": "native",
        }
    ]
    assert comparison["deletions"][0]["page_number"] == 4
    assert comparison["changes"][0]["old"]["search_text_source"] == "ocr"
    assert comparison["changes"][0]["new"]["search_text_source"] == "ocr"
    assert "does not claim redaction" in comparison["qualification"]
    assert len(comparison["old_document_sha256"]) == 64
    assert len(comparison["new_document_sha256"]) == 64


def test_document_comparison_fails_closed_on_bounds_and_bad_page_projections():
    page = {"page_number": 1, "text": "one", "search_text_source": "native"}
    with pytest.raises(ValueError, match="between"):
        compare_document_pages([page], [], max_changes=0)
    with pytest.raises(ValueError, match="duplicate"):
        compare_document_pages([page, page], [], max_changes=2)
    with pytest.raises(ValueError, match="native or ocr"):
        compare_document_pages(
            [{"page_number": 1, "text": "one", "search_text_source": "none"}], [], max_changes=1
        )


def test_source_independence_exposes_counts_and_never_claims_a_verdict():
    result = compute_source_independence(
        [
            {
                "source_id": "SRC_A",
                "publisher": "Agency One",
                "source_url": "https://archives.example.gov/release/1",
                "asset_sha256": "a" * 64,
            },
            {
                "source_id": "src_b",
                "publisher": "Agency Two",
                "source_url": "https://records.example.org/release/2",
                "asset_sha256": "b" * 64,
            },
        ]
    )

    assert result["distinct_counts"] == {
        "source_id": 2,
        "publisher": 2,
        "host": 2,
        "asset_sha256": 2,
    }
    assert result["indicator"] == "multiple_source_ids_observed"
    assert "not an independence verdict" in result["qualification"]


def test_source_independence_marks_incomplete_identity_and_rejects_bad_receipts():
    result = compute_source_independence([{"publisher": "Agency", "source_url": "https://agency.gov/a"}])
    assert result["indicator"] == "source_identity_incomplete"
    assert result["missing_counts"]["asset_sha256"] == 1
    with pytest.raises(ValueError, match="SHA-256"):
        compute_source_independence([{"asset_sha256": "not-a-hash"}])
    with pytest.raises(ValueError, match="HTTP"):
        compute_source_independence([{"source_url": "file:///tmp/receipt"}])


def test_timeline_orders_known_dates_and_preserves_unknown_input_order():
    result = order_timeline_results(
        [
            {"id": "unknown-first", "source_date": None},
            {"id": "late", "source_date": "2025-02-01"},
            {"id": "early", "source_date": "2025-01-02"},
            {"id": "unknown-second", "source_date": ""},
        ],
        max_results=4,
    )

    assert [item["id"] for item in result["known_source_dates"]] == ["early", "late"]
    assert [item["id"] for item in result["unknown_source_dates"]] == ["unknown-first", "unknown-second"]
    assert result["known_count"] == 2
    assert result["unknown_count"] == 2


def test_timeline_rejects_unbounded_or_invalid_dates():
    with pytest.raises(ValueError, match="between"):
        order_timeline_results([{"source_date": "2025-01-01"}], max_results=0)
    with pytest.raises(ValueError, match="ISO date"):
        order_timeline_results([{"source_date": "January 1"}], max_results=1)
