import hashlib
import os
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import httpx


COLLECTOR_VERSION = "sourcery-docarr/0.1.0"


class IntakeRejected(ValueError):
    pass


@dataclass(frozen=True)
class IntakeResult:
    document_id: str
    capture_id: str
    asset_sha256: str
    storage_path: str
    deduplicated: bool


class IntakeService:
    def __init__(self, repository, *, raw_dir, max_download_bytes):
        self.repository = repository
        self.raw_dir = Path(raw_dir)
        self.max_download_bytes = max_download_bytes

    def ingest_url(
        self,
        *,
        case_id: str,
        source_id: str,
        url: str,
        title: str,
        source_date: date | None = None,
        referrer: str | None = None,
    ) -> IntakeResult:
        capture_id = self.repository.start_capture(
            case_id=case_id,
            source_id=source_id,
            url=url,
            referrer=referrer,
            collector=COLLECTOR_VERSION,
        )
        metadata = {}
        status = None
        temporary_path = None
        try:
            case = self.repository.get_case(case_id)
            hostname = (urlparse(url).hostname or "").lower()
            approved_hosts = {host.lower() for host in case["source_policy"].get("approved_hosts", [])}
            if approved_hosts and hostname not in approved_hosts:
                raise IntakeRejected(f"Host {hostname!r} is outside this Case's approved source policy")

            incoming = self.raw_dir / "incoming"
            incoming.mkdir(parents=True, exist_ok=True)
            digest = hashlib.sha256()
            byte_size = 0
            with httpx.Client(follow_redirects=True, timeout=60, trust_env=False) as client:
                with client.stream("GET", url, headers={"Accept": "application/pdf"}) as response:
                    status = response.status_code
                    metadata = _response_metadata(response)
                    response.raise_for_status()
                    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
                    if content_type != "application/pdf":
                        raise IntakeRejected(f"Expected PDF content type, received {content_type or 'unknown'}")
                    declared_length = response.headers.get("content-length")
                    if declared_length and int(declared_length) > self.max_download_bytes:
                        raise IntakeRejected("PDF exceeds the configured download limit")
                    with tempfile.NamedTemporaryFile(dir=incoming, prefix="capture-", delete=False) as output:
                        temporary_path = Path(output.name)
                        for chunk in response.iter_bytes(1024 * 1024):
                            byte_size += len(chunk)
                            if byte_size > self.max_download_bytes:
                                raise IntakeRejected("PDF exceeds the configured download limit")
                            digest.update(chunk)
                            output.write(chunk)

            if temporary_path.read_bytes()[:5] != b"%PDF-":
                raise IntakeRejected("Downloaded content does not have PDF magic bytes")
            sha256 = digest.hexdigest()
            relative_path = Path("sha256") / sha256[:2] / sha256[2:4] / f"{sha256}.pdf"
            destination = self.raw_dir / relative_path
            destination.parent.mkdir(parents=True, exist_ok=True)
            file_already_present = destination.exists()
            if file_already_present:
                temporary_path.unlink()
            else:
                os.replace(temporary_path, destination)
                os.chmod(destination, 0o444)
            temporary_path = None
            document_id, database_deduplicated = self.repository.complete_capture_with_document(
                case_id=case_id,
                source_id=source_id,
                capture_id=capture_id,
                sha256=sha256,
                byte_size=byte_size,
                media_type="application/pdf",
                storage_path=str(relative_path),
                title=title,
                source_date=source_date,
                http_status=status,
                response_metadata=metadata,
            )
            return IntakeResult(
                document_id=document_id,
                capture_id=capture_id,
                asset_sha256=sha256,
                storage_path=str(relative_path),
                deduplicated=file_already_present or database_deduplicated,
            )
        except Exception as error:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            self.repository.fail_capture(
                capture_id,
                error=str(error),
                http_status=status,
                response_metadata=metadata,
            )
            if isinstance(error, IntakeRejected):
                raise
            if isinstance(error, httpx.HTTPError):
                raise IntakeRejected(f"PDF acquisition failed: {error}") from error
            raise


def _response_metadata(response: httpx.Response) -> dict:
    headers = response.headers
    return {
        "final_url": str(response.url),
        "content_type": headers.get("content-type"),
        "content_length": headers.get("content-length"),
        "etag": headers.get("etag"),
        "last_modified": headers.get("last-modified"),
    }
