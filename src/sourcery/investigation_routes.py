"""Additive HTTP contract for the M1 Investigation Spine."""

from __future__ import annotations

import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from pydantic import BaseModel, Field

from sourcery.investigations import (
    InvestigationConflictError,
    InvestigationNotFoundError,
)


def _slugify(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _error_detail(error: Exception) -> str:
    return str(error.args[0]) if isinstance(error, KeyError) and error.args else str(error)


def _call(callback):
    try:
        return callback()
    except InvestigationNotFoundError as error:
        raise HTTPException(status_code=404, detail=_error_detail(error)) from error
    except InvestigationConflictError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


class CaseCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    purpose: str = Field(default="", max_length=4000)
    research_questions: list[str] = Field(default_factory=list, max_length=50)
    source_policy: dict = Field(default_factory=dict)


class SectionCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    display_order: int = Field(default=0, ge=0)


class SectionUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    display_order: int | None = Field(default=None, ge=0)


class ThreadCreateRequest(BaseModel):
    inquiry: str = Field(min_length=1, max_length=4000)
    actor: str = Field(min_length=1, max_length=200)
    title: str | None = Field(default=None, max_length=300)
    section_id: str | None = Field(default=None, max_length=64)
    parent_thread_id: str | None = Field(default=None, max_length=64)
    display_order: int = Field(default=0, ge=0)


class ThreadUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    section_id: str | None = Field(default=None, max_length=64)
    parent_thread_id: str | None = Field(default=None, max_length=64)
    display_order: int | None = Field(default=None, ge=0)


class ThreadRelationCreateRequest(BaseModel):
    target_thread_id: str = Field(min_length=1, max_length=64)
    relation_type: Literal[
        "depends_on", "contradicts", "shares_evidence", "continuation_of", "contributes_to"
    ]
    rationale: str = Field(min_length=1, max_length=4000)
    actor: str = Field(min_length=1, max_length=200)


class RetirementRequest(BaseModel):
    actor: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=4000)


class CurrentReadReferenceRequest(BaseModel):
    page_id: str | None = Field(default=None, max_length=64)
    finding_id: str | None = Field(default=None, max_length=64)
    note: str = Field(min_length=1, max_length=4000)
    display_order: int = Field(default=0, ge=0)


class CurrentReadCreateRequest(BaseModel):
    expected_revision_number: int = Field(ge=0)
    assessment: str = Field(min_length=1, max_length=4000)
    uncertainty_summary: str = Field(default="", max_length=4000)
    next_move: str = Field(default="", max_length=4000)
    change_reason: str = Field(min_length=1, max_length=4000)
    authoring_actor: str = Field(min_length=1, max_length=200)
    authoring_model: str | None = Field(default=None, max_length=200)
    references: list[CurrentReadReferenceRequest] = Field(default_factory=list, max_length=50)


class ThreadStateChangeRequest(BaseModel):
    expected_state: Literal["active", "waiting", "resolved", "dead"]
    new_state: Literal["active", "waiting", "dead"]
    reason: str = Field(min_length=1, max_length=4000)
    actor: str = Field(min_length=1, max_length=200)
    requested_input: str | None = Field(default=None, max_length=4000)
    decline_consequence: str | None = Field(default=None, max_length=4000)
    recommendation: str | None = Field(default=None, max_length=4000)


class ResolutionCreateRequest(BaseModel):
    expected_state: Literal["active", "waiting"]
    basis_current_read_id: str = Field(min_length=1, max_length=64)
    statement: str = Field(min_length=1, max_length=4000)
    remaining_uncertainty: str = Field(default="", max_length=4000)
    stop_reason: str = Field(min_length=1, max_length=4000)
    accepted_by: str = Field(min_length=1, max_length=200)
    supersedes_resolution_id: str | None = Field(default=None, max_length=64)
    supersession_reason: str | None = Field(default=None, max_length=4000)


class ReopenRequest(BaseModel):
    expected_state: Literal["resolved", "dead"]
    reason: str = Field(min_length=1, max_length=4000)
    actor: str = Field(min_length=1, max_length=200)


class FindingContributionCreateRequest(BaseModel):
    thread_id: str = Field(min_length=1, max_length=64)
    resolution_id: str | None = Field(default=None, max_length=64)
    contribution_note: str = Field(min_length=1, max_length=4000)
    display_order: int = Field(default=0, ge=0)
    created_by: str = Field(min_length=1, max_length=200)


def create_investigation_router(repository, service):
    router = APIRouter(prefix="/api")

    @router.get("/cases")
    def list_cases(limit: int = Query(default=50, ge=1, le=50)):
        return {"cases": _call(lambda: service.list_cases(limit=limit))}

    @router.post("/cases", status_code=status.HTTP_201_CREATED)
    def create_case(request: CaseCreateRequest, response: Response):
        title = " ".join(request.title.split())
        if not title or not _slugify(title):
            raise HTTPException(status_code=400, detail="Title must produce a non-empty slug")
        if any(not isinstance(question, str) or len(question.strip()) > 2000 for question in request.research_questions):
            raise HTTPException(status_code=400, detail="Each research question must contain at most 2000 characters")
        existing = _call(lambda: service.get_case_by_slug(_slugify(title)))
        if existing is not None:
            if existing["title"] != title:
                raise HTTPException(status_code=409, detail="Case slug belongs to a differently spelled Title")
            for incoming, stored, label in (
                (request.purpose.strip(), existing["purpose"], "purpose"),
                (request.research_questions, existing["research_questions"], "research_questions"),
                (request.source_policy, existing["source_policy"], "source_policy"),
            ):
                if incoming and stored and incoming != stored:
                    raise HTTPException(status_code=409, detail=f"Case {label} conflicts with established metadata")
        case = _call(
            lambda: repository.create_case(
                name=title,
                purpose=request.purpose.strip(),
                research_questions=request.research_questions,
                source_policy=request.source_policy,
            )
        )
        payload = _call(lambda: service.get_case(case["id"]))
        if existing is not None:
            response.status_code = status.HTTP_200_OK
        return {"case": payload}

    @router.get("/cases/{case_id}")
    def get_case(case_id: str):
        return {"case": _call(lambda: service.get_case(case_id))}

    @router.get("/cases/{case_id}/brief")
    def get_case_brief(case_id: str):
        return {"brief": _call(lambda: service.get_case_brief(case_id))}

    @router.get("/cases/{case_id}/sections")
    def list_sections(case_id: str):
        return {"sections": _call(lambda: service.list_sections(case_id))}

    @router.post("/cases/{case_id}/sections", status_code=status.HTTP_201_CREATED)
    def create_section(case_id: str, request: SectionCreateRequest):
        return {"section": _call(lambda: service.create_section(case_id=case_id, **request.model_dump()))}

    @router.patch("/sections/{section_id}")
    def update_section(section_id: str, request: SectionUpdateRequest):
        values = {field: getattr(request, field) for field in request.model_fields_set}
        return {"section": _call(lambda: service.update_section(section_id, **values))}

    @router.delete("/sections/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_section(section_id: str):
        _call(lambda: service.delete_section(section_id))

    @router.get("/cases/{case_id}/threads")
    def list_threads(
        case_id: str,
        state_filter: Literal["active", "waiting", "resolved", "dead"] | None = Query(default=None, alias="state"),
        limit: int = Query(default=50, ge=1, le=200),
    ):
        return {"threads": _call(lambda: service.list_threads(case_id, state=state_filter, limit=limit))}

    @router.post("/cases/{case_id}/threads", status_code=status.HTTP_201_CREATED)
    def create_thread(case_id: str, request: ThreadCreateRequest):
        return _call(lambda: service.create_thread(case_id=case_id, **request.model_dump()))

    @router.get("/threads/{thread_id}")
    def get_thread(
        thread_id: str,
        current_read_limit: int = Query(default=50, ge=1, le=50),
        state_history_limit: int = Query(default=100, ge=1, le=100),
        resolution_limit: int = Query(default=50, ge=1, le=50),
    ):
        return {
            "thread": _call(
                lambda: service.get_thread(
                    thread_id,
                    current_read_limit=current_read_limit,
                    state_history_limit=state_history_limit,
                    resolution_limit=resolution_limit,
                )
            )
        }

    @router.patch("/threads/{thread_id}")
    def update_thread(thread_id: str, request: ThreadUpdateRequest):
        values = {field: getattr(request, field) for field in request.model_fields_set}
        return {"thread": _call(lambda: service.update_thread(thread_id, **values))}

    @router.post("/threads/{thread_id}/relations", status_code=status.HTTP_201_CREATED)
    def create_thread_relation(thread_id: str, request: ThreadRelationCreateRequest, response: Response):
        relation, created = _call(
            lambda: service.create_thread_relation(source_thread_id=thread_id, **request.model_dump())
        )
        if not created:
            response.status_code = status.HTTP_200_OK
        return {"relation": relation}

    @router.post("/thread-relations/{relation_id}/retirements", status_code=status.HTTP_201_CREATED)
    def retire_thread_relation(relation_id: str, request: RetirementRequest, response: Response):
        relation, created = _call(
            lambda: service.retire_thread_relation(relation_id, actor=request.actor, reason=request.reason)
        )
        if not created:
            response.status_code = status.HTTP_200_OK
        return {"relation": relation}

    @router.get("/threads/{thread_id}/current-reads")
    def list_current_reads(thread_id: str, limit: int = Query(default=50, ge=1, le=50)):
        return {"current_reads": _call(lambda: service.list_current_reads(thread_id, limit=limit))}

    @router.post("/threads/{thread_id}/current-reads", status_code=status.HTTP_201_CREATED)
    def append_current_read(thread_id: str, request: CurrentReadCreateRequest):
        payload = request.model_dump()
        payload["references"] = [reference.model_dump() for reference in request.references]
        return {"current_read": _call(lambda: service.append_current_read(thread_id=thread_id, **payload))}

    @router.post("/threads/{thread_id}/state-changes", status_code=status.HTTP_201_CREATED)
    def transition_thread_state(thread_id: str, request: ThreadStateChangeRequest):
        return _call(lambda: service.transition_thread_state(thread_id=thread_id, **request.model_dump()))

    @router.post("/threads/{thread_id}/resolutions", status_code=status.HTTP_201_CREATED)
    def accept_resolution(thread_id: str, request: ResolutionCreateRequest):
        # This is a direct attributed HTTP/UI workflow operation only. It is
        # deliberately not presented as authenticated authority in M1.
        return _call(lambda: service.accept_resolution(thread_id=thread_id, **request.model_dump()))

    @router.post("/threads/{thread_id}/reopenings", status_code=status.HTTP_201_CREATED)
    def reopen_thread(thread_id: str, request: ReopenRequest):
        return _call(lambda: service.reopen_thread(thread_id=thread_id, **request.model_dump()))

    @router.get("/findings/{finding_id}/contributions")
    def get_finding_contributions(finding_id: str, include_withdrawn: bool = Query(default=True)):
        return _call(
            lambda: service.get_finding_contributions(finding_id, include_withdrawn=include_withdrawn)
        )

    @router.post("/findings/{finding_id}/contributions", status_code=status.HTTP_201_CREATED)
    def add_finding_contribution(finding_id: str, request: FindingContributionCreateRequest, response: Response):
        contribution, created = _call(
            lambda: service.add_finding_contribution(finding_id=finding_id, **request.model_dump())
        )
        if not created:
            response.status_code = status.HTTP_200_OK
        return {"contribution": contribution}

    @router.post(
        "/findings/{finding_id}/contributions/{contribution_id}/withdrawals",
        status_code=status.HTTP_201_CREATED,
    )
    def withdraw_finding_contribution(
        finding_id: str,
        contribution_id: str,
        request: RetirementRequest,
        response: Response,
    ):
        contribution, created = _call(
            lambda: service.withdraw_finding_contribution(
                finding_id=finding_id,
                contribution_id=contribution_id,
                actor=request.actor,
                reason=request.reason,
            )
        )
        if not created:
            response.status_code = status.HTTP_200_OK
        return {"contribution": contribution}

    return router
