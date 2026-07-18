import re


STATE_STYLES = {
    "hypothesis": "red_string",
    "inferred": "dashed",
    "evidenced": "solid",
    "snipped": "snipped",
}
EVIDENCE_ROLES = {"supporting", "contradicting", "limiting"}


class StaleProposalError(ValueError):
    pass


def normalize_excerpt(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def required_text(value: str, label: str, maximum: int = 4000) -> str:
    normalized = re.sub(r"\s+", " ", value.strip())
    if not normalized:
        raise ValueError(f"{label} is required")
    if len(normalized) > maximum:
        raise ValueError(f"{label} exceeds {maximum} characters")
    return normalized


def optional_text(value: str | None, label: str, maximum: int = 4000) -> str:
    if value is None:
        return ""
    normalized = re.sub(r"\s+", " ", value.strip())
    if len(normalized) > maximum:
        raise ValueError(f"{label} exceeds {maximum} characters")
    return normalized


def style_for_status(status: str) -> str:
    try:
        return STATE_STYLES[status]
    except KeyError as error:
        raise ValueError(f"Unsupported edge status: {status}") from error
