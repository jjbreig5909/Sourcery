from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import httpx

from sourcery.feeds import FEDERAL_REGISTER_API_HOST, FEDERAL_REGISTER_DOCUMENT_TYPES


FIELDS = (
    "document_number",
    "title",
    "publication_date",
    "pdf_url",
    "html_url",
    "raw_text_url",
)


@dataclass(frozen=True)
class DiscoveryBatch:
    documents: tuple[dict, ...]
    request_urls: tuple[str, ...]
    reported_count: int


def _approved_url(
    value: str,
    *,
    hosts: set[str],
    label: str,
    path_prefix: str | None = None,
    document_type: str | None = None,
) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port:
        raise ValueError(f"{label} is not an approved HTTPS URL")
    if (parsed.hostname or "").lower() not in hosts:
        raise ValueError(f"{label} host is outside the approved source policy")
    if path_prefix and not parsed.path.startswith(path_prefix):
        raise ValueError(f"{label} path is outside the approved source policy")
    if document_type is not None:
        values = parse_qs(parsed.query).get("conditions[type][]")
        if values != [document_type]:
            raise ValueError(f"{label} does not preserve the approved document type")
    return value


class FederalRegisterConnector:
    def __init__(self, *, client: httpx.Client | None = None):
        self.client = client

    def discover(self, configuration: dict) -> DiscoveryBatch:
        if self.client is not None:
            return self._discover(self.client, configuration)
        with httpx.Client(
            follow_redirects=True,
            timeout=30,
            trust_env=False,
            headers={"User-Agent": "Sourcery Docarr/0.2 (private primary-source research)"},
        ) as client:
            return self._discover(client, configuration)

    @staticmethod
    def _discover(client: httpx.Client, configuration: dict) -> DiscoveryBatch:
        api_url = _approved_url(
            configuration["api_url"],
            hosts={FEDERAL_REGISTER_API_HOST},
            label="Federal Register API URL",
            path_prefix="/api/v1/documents",
        )
        pdf_hosts = {host.lower() for host in configuration["pdf_hosts"]}
        maximum = int(configuration["max_documents"])
        if not 1 <= maximum <= 1000:
            raise ValueError("Federal Register discovery must be capped between 1 and 1000 documents")
        document_type = configuration.get("document_type")
        if document_type is not None and document_type not in FEDERAL_REGISTER_DOCUMENT_TYPES:
            raise ValueError("Federal Register discovery document_type is not approved")
        params = [
            ("conditions[publication_date][gte]", configuration["publication_date_gte"]),
            ("conditions[publication_date][lte]", configuration["publication_date_lte"]),
            *([("conditions[type][]", document_type)] if document_type else []),
            ("order", configuration["order"]),
            ("per_page", "100"),
            *(("fields[]", field) for field in FIELDS),
        ]
        documents = []
        seen = set()
        request_urls = []
        reported_count = 0
        next_url = api_url
        first_request = True
        while next_url and len(documents) < maximum:
            _approved_url(
                next_url,
                hosts={FEDERAL_REGISTER_API_HOST},
                label="Federal Register pagination URL",
                path_prefix="/api/v1/documents",
                document_type=document_type if not first_request else None,
            )
            response = client.get(next_url, params=params if first_request else None)
            response.raise_for_status()
            request_url = str(response.request.url)
            request_urls.append(request_url)
            payload = response.json()
            if first_request:
                reported_count = int(payload.get("count", 0))
            for result in payload.get("results", []):
                external_id = str(result["document_number"]).strip()
                if not external_id or external_id in seen:
                    continue
                pdf_url = _approved_url(
                    result["pdf_url"],
                    hosts=pdf_hosts,
                    label="Federal Register PDF URL",
                )
                referrer = _approved_url(
                    result["html_url"],
                    hosts={FEDERAL_REGISTER_API_HOST},
                    label="Federal Register HTML receipt URL",
                    path_prefix="/documents/",
                )
                seen.add(external_id)
                documents.append(
                    {
                        "external_id": external_id,
                        "title": str(result["title"]).strip(),
                        "source_date": result["publication_date"],
                        "url": pdf_url,
                        "referrer": referrer,
                        "discovery_url": request_url,
                    }
                )
                if len(documents) >= maximum:
                    break
            next_url = payload.get("next_page_url")
            first_request = False
        return DiscoveryBatch(
            documents=tuple(documents),
            request_urls=tuple(request_urls),
            reported_count=reported_count,
        )
