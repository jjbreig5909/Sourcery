"""Pure, bounded M3 evidence-comparison helpers.

These helpers deliberately describe observable document and citation metadata.
They do not decide whether a revision is a redaction or whether sources are
independent; those remain review judgments with evidence receipts.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from hashlib import sha256
import re
from unicodedata import normalize as unicode_normalize
from urllib.parse import urlparse


_MAX_COMPARISON_PAGES = 10_000
_MAX_TIMELINE_RESULTS = 1_000
_ENTITY_NAME_MAX_LENGTH = 300
_HASH_RE = re.compile(r"^[0-9a-f]{64}$")
_WHITESPACE_RE = re.compile(r"\s+")
_TEXT_SOURCES = frozenset({"native", "ocr"})


def normalize_entity_name(value: str) -> str:
    """Return the conservative key used to compare an entity name or alias.

    Unicode compatibility normalization, whitespace collapsing, and casefolding
    make benign spelling variations comparable without stripping punctuation or
    otherwise asserting that two different names identify the same entity.
    """
    if not isinstance(value, str):
        raise TypeError("Entity name must be a string")
    normalized = _WHITESPACE_RE.sub(" ", unicode_normalize("NFKC", value).strip()).casefold()
    if not normalized:
        raise ValueError("Entity name must not be empty")
    if len(normalized) > _ENTITY_NAME_MAX_LENGTH:
        raise ValueError(f"Entity name must be at most {_ENTITY_NAME_MAX_LENGTH} characters")
    return normalized


def normalize_entity_alias(value: str) -> str:
    """Normalize an alias with the same conservative rules as a canonical name."""
    return normalize_entity_name(value)


def _text_hash(value: str) -> str:
    return sha256(value.encode("utf-8")).hexdigest()


def _page_projection(pages: Sequence[Mapping[str, object]], *, label: str) -> dict[int, dict]:
    if not isinstance(pages, Sequence) or isinstance(pages, (str, bytes)):
        raise TypeError(f"{label} pages must be a sequence of mappings")
    if len(pages) > _MAX_COMPARISON_PAGES:
        raise ValueError(f"{label} pages exceed the {_MAX_COMPARISON_PAGES}-page safety limit")

    projected: dict[int, dict] = {}
    for page in pages:
        if not isinstance(page, Mapping):
            raise TypeError(f"{label} page must be a mapping")
        number = page.get("page_number")
        text = page.get("text")
        text_source = page.get("search_text_source")
        if not isinstance(number, int) or isinstance(number, bool) or number < 1:
            raise ValueError(f"{label} page_number must be a positive integer")
        if number in projected:
            raise ValueError(f"{label} pages contain duplicate page_number {number}")
        if not isinstance(text, str):
            raise TypeError(f"{label} page text must be a string")
        if text_source not in _TEXT_SOURCES:
            raise ValueError(f"{label} page search_text_source must be native or ocr")
        projected[number] = {
            "page_number": number,
            "text_sha256": _text_hash(text),
            "search_text_source": text_source,
        }
    return projected


def _document_hash(pages: Mapping[int, Mapping[str, object]]) -> str:
    canonical = "\n".join(
        f"{number}:{page['text_sha256']}:{page['search_text_source']}"
        for number, page in sorted(pages.items())
    )
    return _text_hash(canonical)


def compare_document_pages(
    old_pages: Sequence[Mapping[str, object]],
    new_pages: Sequence[Mapping[str, object]],
    max_changes: int,
) -> dict:
    """Compare bounded page projections without assigning a cause to a change.

    Inputs are intentionally reduced to page number, selected searchable text,
    and its ``native`` or ``ocr`` source label.  The result says only that text
    was added, removed, or changed; it never characterizes the change as a
    redaction, revision intent, or provenance conclusion.
    """
    if not isinstance(max_changes, int) or isinstance(max_changes, bool) or not 1 <= max_changes <= _MAX_COMPARISON_PAGES:
        raise ValueError(f"max_changes must be between 1 and {_MAX_COMPARISON_PAGES}")
    old = _page_projection(old_pages, label="old")
    new = _page_projection(new_pages, label="new")
    additions = []
    deletions = []
    changes = []

    for page_number in sorted(set(old) | set(new)):
        before = old.get(page_number)
        after = new.get(page_number)
        if before is None:
            additions.append(after)
        elif after is None:
            deletions.append(before)
        elif before != after:
            changes.append({"page_number": page_number, "old": before, "new": after})

    total = len(additions) + len(deletions) + len(changes)
    if total > max_changes:
        raise ValueError(f"Document comparison found {total} changes, exceeding max_changes={max_changes}")
    return {
        "old_document_sha256": _document_hash(old),
        "new_document_sha256": _document_hash(new),
        "additions": additions,
        "deletions": deletions,
        "changes": changes,
        "change_count": total,
        "max_changes": max_changes,
        "qualification": "Observed text differences only; this comparison does not claim redaction or intent.",
    }


def _optional_text(metadata: Mapping[str, object], key: str) -> str | None:
    value = metadata.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"Citation {key} must be a string when supplied")
    value = value.strip()
    return value or None


def _citation_host(value: str | None) -> str | None:
    if value is None:
        return None
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Citation source_url must be a credential-free HTTP(S) URL")
    return parsed.hostname.casefold()


def compute_source_independence(citations: Sequence[Mapping[str, object]]) -> dict:
    """Expose source-diversity indicators without declaring sources independent."""
    if not isinstance(citations, Sequence) or isinstance(citations, (str, bytes)):
        raise TypeError("Citations must be a sequence of mappings")
    if not citations:
        raise ValueError("At least one citation is required")

    values = {"source_id": set(), "publisher": set(), "host": set(), "asset_sha256": set()}
    missing = {key: 0 for key in values}
    for citation in citations:
        if not isinstance(citation, Mapping):
            raise TypeError("Citation must be a mapping")
        source_id = _optional_text(citation, "source_id")
        publisher = _optional_text(citation, "publisher")
        source_url = _optional_text(citation, "source_url")
        asset_sha256 = _optional_text(citation, "asset_sha256")
        if asset_sha256 is not None and not _HASH_RE.fullmatch(asset_sha256.casefold()):
            raise ValueError("Citation asset_sha256 must be a 64-character hexadecimal SHA-256")
        fields = {
            "source_id": source_id.casefold() if source_id else None,
            "publisher": publisher.casefold() if publisher else None,
            "host": _citation_host(source_url),
            "asset_sha256": asset_sha256.casefold() if asset_sha256 else None,
        }
        for key, value in fields.items():
            if value is None:
                missing[key] += 1
            else:
                values[key].add(value)

    source_count = len(values["source_id"])
    if missing["source_id"]:
        indicator = "source_identity_incomplete"
    elif source_count == 1:
        indicator = "one_source_id_observed"
    else:
        indicator = "multiple_source_ids_observed"
    return {
        "citation_count": len(citations),
        "distinct_counts": {key: len(value) for key, value in values.items()},
        "missing_counts": missing,
        "indicator": indicator,
        "qualification": (
            "Indicator only, not an independence verdict: shared publishers, mirrors, "
            "common provenance, and unrecorded relationships can make apparently distinct sources dependent."
        ),
    }


def order_timeline_results(results: Sequence[Mapping[str, object]], max_results: int) -> dict:
    """Sort dated results while preserving unknown-date input order separately."""
    if not isinstance(max_results, int) or isinstance(max_results, bool) or not 1 <= max_results <= _MAX_TIMELINE_RESULTS:
        raise ValueError(f"max_results must be between 1 and {_MAX_TIMELINE_RESULTS}")
    if not isinstance(results, Sequence) or isinstance(results, (str, bytes)):
        raise TypeError("Timeline results must be a sequence of mappings")
    if len(results) > max_results:
        raise ValueError(f"Timeline has {len(results)} results, exceeding max_results={max_results}")

    known = []
    unknown = []
    for position, result in enumerate(results):
        if not isinstance(result, Mapping):
            raise TypeError("Timeline result must be a mapping")
        source_date = result.get("source_date")
        item = dict(result)
        if source_date is None or source_date == "":
            unknown.append(item)
            continue
        if not isinstance(source_date, str):
            raise TypeError("Timeline source_date must be an ISO date string or null")
        try:
            parsed_date = date.fromisoformat(source_date)
        except ValueError as error:
            raise ValueError("Timeline source_date must be an ISO date") from error
        known.append((parsed_date, position, item))
    known.sort(key=lambda entry: (entry[0], entry[1]))
    return {
        "known_source_dates": [item for _parsed_date, _position, item in known],
        "unknown_source_dates": unknown,
        "known_count": len(known),
        "unknown_count": len(unknown),
        "qualification": "Unknown source dates are separated rather than inferred from acquisition order or identifiers.",
    }
