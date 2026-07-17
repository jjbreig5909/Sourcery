import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

from sourcery.ids import new_id


ALLOWED_STATUSES = {"lead", "draft", "verified", "published", "corrected", "retired"}


class FindingService:
    def __init__(self, repository, *, findings_dir):
        self.repository = repository
        self.findings_dir = Path(findings_dir)

    def create_finding(
        self,
        *,
        case_id,
        title,
        question,
        status,
        current_assessment,
        citations,
        counterevidence,
        coverage_limitations,
        authoring_agent,
        authoring_model=None,
    ):
        if status not in ALLOWED_STATUSES:
            raise ValueError(f"Unsupported Finding status: {status}")
        page_ids = [citation["page_id"] for citation in citations]
        if not self.repository.citations_belong_to_case(case_id, page_ids):
            raise ValueError("At least one cited page does not belong to this Case")
        case = self.repository.get_case(case_id)
        if case is None:
            raise ValueError(f"Unknown Case: {case_id}")
        finding_id = new_id("finding")
        now = datetime.now(timezone.utc)
        enriched_citations = []
        for citation in citations:
            page = self.repository.get_page(citation["page_id"])
            enriched_citations.append(
                {
                    **citation,
                    "document_id": page["document_id"],
                    "document_title": page["document_title"],
                    "page_number": page["page_number"],
                    "asset_sha256": page["asset_sha256"],
                    "lightbox_url": page["lightbox_url"],
                    "source_url": page["source_url"],
                }
            )
        front_matter = {
            "id": finding_id,
            "case": case_id,
            "case_slug": case["slug"],
            "title": title,
            "research_question": question,
            "status": status,
            "created": now.isoformat(),
            "updated": now.isoformat(),
            "authoring_agent": authoring_agent,
            "authoring_model": authoring_model,
            "citations": enriched_citations,
        }
        markdown = _render_markdown(
            front_matter=front_matter,
            title=title,
            question=question,
            assessment=current_assessment,
            citations=enriched_citations,
            counterevidence=counterevidence,
            coverage_limitations=coverage_limitations,
        )
        relative_path = Path("cases") / case["slug"] / "findings" / f"{finding_id}.md"
        destination = self.findings_dir / relative_path
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=destination.parent,
                prefix=f".{finding_id}-",
                suffix=".tmp",
                delete=False,
            ) as temporary:
                temporary.write(markdown)
                temporary.flush()
                os.fsync(temporary.fileno())
                temporary_path = Path(temporary.name)
            os.replace(temporary_path, destination)
            os.chmod(destination, 0o644)
            temporary_path = None
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        cached = self.repository.cache_finding(
            {
                "id": finding_id,
                "case_id": case_id,
                "title": title,
                "question": question,
                "status": status,
                "current_assessment": current_assessment,
                "content": markdown,
                "path": str(relative_path),
                "citations": enriched_citations,
                "counterevidence": counterevidence,
                "coverage_limitations": coverage_limitations,
                "authoring_agent": authoring_agent,
                "authoring_model": authoring_model,
                "created_at": now,
                "updated_at": now,
            }
        )
        return cached


def _render_markdown(*, front_matter, title, question, assessment, citations, counterevidence, coverage_limitations):
    yaml_text = yaml.safe_dump(front_matter, sort_keys=False, allow_unicode=True).strip()
    evidence_lines = [
        f"- [{citation['document_title']}, page {citation['page_number']}]({citation['lightbox_url']}) — {citation['supports']}"
        for citation in citations
    ] or ["- No supporting citation recorded."]
    counter_lines = [f"- {item}" for item in counterevidence] or ["- No counterevidence identified in the searched scope."]
    return "\n".join(
        [
            "---",
            yaml_text,
            "---",
            "",
            f"# {title}",
            "",
            "## Research question",
            "",
            question,
            "",
            "## Current assessment",
            "",
            assessment,
            "",
            "## Evidence",
            "",
            *evidence_lines,
            "",
            "## Counterevidence",
            "",
            *counter_lines,
            "",
            "## Coverage limitations",
            "",
            coverage_limitations,
            "",
        ]
    )
