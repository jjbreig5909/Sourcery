from copy import deepcopy

import httpx
import pytest

from sourcery.federal_register import FederalRegisterConnector


CONFIG = {
    "api_url": "https://www.federalregister.gov/api/v1/documents.json",
    "pdf_hosts": ["www.govinfo.gov"],
    "publication_date_gte": "2025-01-01",
    "publication_date_lte": "2025-01-15",
    "order": "oldest",
    "max_documents": 1000,
}


def _document(number, *, pdf_host="www.govinfo.gov", html_host="www.federalregister.gov"):
    return {
        "document_number": number,
        "title": f"Federal Register document {number}",
        "publication_date": "2025-01-02",
        "pdf_url": f"https://{pdf_host}/content/pkg/FR-2025-01-02/pdf/{number}.pdf",
        "html_url": f"https://{html_host}/documents/2025/01/02/{number}/fixture",
        "raw_text_url": f"https://www.federalregister.gov/documents/full_text/text/2025/01/02/{number}.txt",
    }


def test_discovery_follows_official_cursor_and_preserves_receipts():
    responses = {
        "1": {
            "count": 3,
            "total_pages": 2,
            "next_page_url": "https://www.federalregister.gov/api/v1/documents.json?page=2&cursor=fixture",
            "results": [_document("2025-00001"), _document("2025-00002")],
        },
        "2": {
            "count": 3,
            "total_pages": 2,
            "next_page_url": None,
            "results": [_document("2025-00003")],
        },
    }

    def handler(request):
        page = request.url.params.get("page", "1")
        return httpx.Response(200, json=responses[page], request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        batch = FederalRegisterConnector(client=client).discover(CONFIG)

    assert [item["external_id"] for item in batch.documents] == [
        "2025-00001",
        "2025-00002",
        "2025-00003",
    ]
    assert batch.documents[0] == {
        "external_id": "2025-00001",
        "title": "Federal Register document 2025-00001",
        "source_date": "2025-01-02",
        "url": "https://www.govinfo.gov/content/pkg/FR-2025-01-02/pdf/2025-00001.pdf",
        "referrer": "https://www.federalregister.gov/documents/2025/01/02/2025-00001/fixture",
        "discovery_url": batch.request_urls[0],
    }
    assert len(batch.request_urls) == 2
    assert batch.reported_count == 3


def test_discovery_sends_and_preserves_the_optional_presidential_documents_filter():
    configuration = {**CONFIG, "document_type": "PRESDOCU"}
    requests = []

    def handler(request):
        requests.append(request)
        page = request.url.params.get("page", "1")
        if page == "1":
            return httpx.Response(
                200,
                json={
                    "count": 2,
                    "next_page_url": (
                        "https://www.federalregister.gov/api/v1/documents.json?"
                        "page=2&conditions%5Btype%5D%5B%5D=PRESDOCU"
                    ),
                    "results": [_document("2025-00001")],
                },
                request=request,
            )
        return httpx.Response(
            200,
            json={"count": 2, "next_page_url": None, "results": [_document("2025-00002")]},
            request=request,
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        batch = FederalRegisterConnector(client=client).discover(configuration)

    assert [item["external_id"] for item in batch.documents] == ["2025-00001", "2025-00002"]
    assert requests[0].url.params.get("conditions[type][]") == "PRESDOCU"
    assert requests[1].url.params.get("conditions[type][]") == "PRESDOCU"


def test_filtered_discovery_rejects_a_pagination_url_that_loses_its_document_type():
    configuration = {**CONFIG, "document_type": "PRESDOCU"}

    def handler(request):
        return httpx.Response(
            200,
            json={
                "count": 1,
                "next_page_url": "https://www.federalregister.gov/api/v1/documents.json?page=2",
                "results": [_document("2025-00001")],
            },
            request=request,
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError, match="does not preserve the approved document type"):
            FederalRegisterConnector(client=client).discover(configuration)


def test_discovery_caps_at_1000_and_collapses_external_ids():
    documents = [_document(f"2025-{number:05d}") for number in range(1, 1002)]
    documents.insert(20, deepcopy(documents[0]))

    def handler(request):
        return httpx.Response(
            200,
            json={"count": 1001, "total_pages": 1, "next_page_url": None, "results": documents},
            request=request,
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        batch = FederalRegisterConnector(client=client).discover(CONFIG)

    assert len(batch.documents) == 1000
    assert len({item["external_id"] for item in batch.documents}) == 1000
    assert batch.documents[-1]["external_id"] == "2025-01000"


@pytest.mark.parametrize(
    ("response_change", "message"),
    [
        (
            lambda response: response.update(next_page_url="https://example.test/api/v1/documents.json?page=2"),
            "pagination URL",
        ),
        (lambda response: response["results"][0].update(pdf_url="https://example.test/file.pdf"), "PDF URL"),
        (
            lambda response: response["results"][0].update(html_url="https://example.test/document"),
            "HTML receipt URL",
        ),
    ],
)
def test_discovery_rejects_host_drift(response_change, message):
    response = {
        "count": 1,
        "total_pages": 1,
        "next_page_url": None,
        "results": [_document("2025-00001")],
    }
    response_change(response)

    def handler(request):
        return httpx.Response(200, json=response, request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError, match=message):
            FederalRegisterConnector(client=client).discover(CONFIG)
