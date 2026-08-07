from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from sourcery.compounds import StaleFindingRecheckError
from sourcery.edge_review import StaleProposalError


class PinRequest(BaseModel):
    page_id: str | None = None
    entity_id: str | None = None
    note: str = Field(default="", max_length=2000)
    x: int = 10
    y: int = 10


class PositionRequest(BaseModel):
    x: int
    y: int


class EdgeRequest(BaseModel):
    source_card_id: str
    target_card_id: str
    relationship: str = Field(min_length=1, max_length=2000)


class PullRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    queries: list[str] = Field(min_length=1, max_length=5)
    limit: int = Field(default=5, ge=1, le=10)


class DecisionRequest(BaseModel):
    outcome: Literal["accepted", "rejected"]
    reviewer: str = Field(min_length=1, max_length=200)
    decision_note: str = Field(default="", max_length=2000)
    relationship: str | None = Field(default=None, max_length=2000)
    status: Literal["hypothesis", "inferred", "evidenced", "snipped"] | None = None
    rationale: str | None = Field(default=None, max_length=4000)
    inference: str | None = Field(default=None, max_length=4000)


class FindingRecheckDecisionRequest(BaseModel):
    outcome: Literal["accepted", "rejected"]
    reviewer: str = Field(min_length=1, max_length=200)
    decision_note: str = Field(min_length=1, max_length=2000)


def _call(operation):
    try:
        return operation()
    except (StaleProposalError, StaleFindingRecheckError) as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except ValueError as error:
        status = 404 if str(error).startswith("Unknown") else 400
        raise HTTPException(status_code=status, detail=str(error)) from error


def create_corkboard_router(service, *, compounds_service=None):
    router = APIRouter(prefix="/api")

    @router.get("/cases/{case_id}/corkboards")
    def list_corkboards(case_id: str):
        return {"corkboards": _call(lambda: service.list_corkboards(case_id))}

    @router.post("/corkboards/{corkboard_id}/pins")
    def pin(corkboard_id: str, request: PinRequest):
        return {
            "card": _call(
                lambda: service.pin_card(
                    corkboard_id=corkboard_id,
                    **request.model_dump(),
                )
            )
        }

    @router.patch("/corkboards/{corkboard_id}/cards/{card_id}")
    def move(corkboard_id: str, card_id: str, request: PositionRequest):
        return {
            "card": _call(
                lambda: service.update_card_position(
                    corkboard_id,
                    card_id,
                    **request.model_dump(),
                )
            )
        }

    @router.post("/corkboards/{corkboard_id}/edges")
    def connect(corkboard_id: str, request: EdgeRequest):
        return {
            "edge": _call(
                lambda: service.connect_cards(
                    corkboard_id=corkboard_id,
                    **request.model_dump(),
                )
            )
        }

    @router.post("/corkboards/{corkboard_id}/edges/{edge_id}/pulls")
    def pull(corkboard_id: str, edge_id: str, request: PullRequest):
        return {
            "pull": _call(
                lambda: service.pull_thread(
                    corkboard_id=corkboard_id,
                    edge_id=edge_id,
                    **request.model_dump(),
                )
            )
        }

    @router.post(
        "/corkboards/{corkboard_id}/edges/{edge_id}/proposals/{proposal_id}/decisions"
    )
    def decide(
        corkboard_id: str,
        edge_id: str,
        proposal_id: str,
        request: DecisionRequest,
    ):
        return _call(
            lambda: service.decide_edge_revision(
                corkboard_id,
                edge_id,
                proposal_id,
                **request.model_dump(),
            )
        )

    if compounds_service is not None:
        @router.post("/findings/{finding_id}/rechecks/{proposal_id}/decisions")
        def decide_finding_recheck(
            finding_id: str,
            proposal_id: str,
            request: FindingRecheckDecisionRequest,
        ):
            return _call(
                lambda: compounds_service.decide_finding_recheck(
                    finding_id=finding_id,
                    proposal_id=proposal_id,
                    **request.model_dump(),
                )
            )

    return router
