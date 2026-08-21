import html
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from sourcery.compounds import CaseCompoundsService
from sourcery.config import get_settings
from sourcery.corkboard import CorkboardService
from sourcery.corkboard_routes import create_corkboard_router
from sourcery.database import Database
from sourcery.investigation_routes import create_investigation_router
from sourcery.investigations import InvestigationNotFoundError, InvestigationService
from sourcery.jobs import JobQueue
from sourcery.librarian import Librarian
from sourcery.ocr import OcrProfile
from sourcery.repository import Repository


PACKAGE_DIR = Path(__file__).resolve().parent


def _highlight(text: str, query: str | None) -> Markup:
    if not query:
        return Markup(html.escape(text))
    pattern = re.compile(re.escape(query), re.IGNORECASE)
    parts = []
    cursor = 0
    for match in pattern.finditer(text):
        parts.append(html.escape(text[cursor:match.start()]))
        parts.append(f"<mark>{html.escape(match.group(0))}</mark>")
        cursor = match.end()
    parts.append(html.escape(text[cursor:]))
    return Markup("".join(parts))


def create_app(
    repository,
    *,
    raw_dir,
    corkboard_service=None,
    compounds_service=None,
    operations=None,
    ocr_profile=None,
    investigation_service=None,
):
    application = FastAPI(title="Sourcery", version="0.1.0")
    raw_root = Path(raw_dir).resolve()
    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
    librarian = Librarian(repository, operations=operations, ocr_profile=ocr_profile)
    application.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")
    if corkboard_service is not None:
        application.include_router(create_corkboard_router(corkboard_service, compounds_service=compounds_service))
    if investigation_service is not None:
        application.include_router(create_investigation_router(repository, investigation_service))

    @application.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @application.get("/api/cases/{case_id}/pulse")
    def case_pulse(case_id: str):
        pulse = operations.get_case_pulse(case_id) if operations is not None else None
        if pulse is None:
            raise HTTPException(status_code=404, detail="Case Pulse not found")
        return pulse

    @application.get("/api/cases/{case_id}/coverage")
    def case_coverage(case_id: str):
        if repository.get_case(case_id) is None:
            raise HTTPException(status_code=404, detail="Case not found")
        return librarian.get_case_coverage(case_id)

    @application.get("/api/pages/{page_id}")
    def page(page_id: str):
        if repository.get_page(page_id) is None:
            raise HTTPException(status_code=404, detail="Page not found")
        return librarian.get_page(page_id)

    @application.get("/assets/{sha256}")
    def asset(sha256: str):
        if not re.fullmatch(r"[a-f0-9]{64}", sha256):
            raise HTTPException(status_code=404, detail="Asset not found")
        record = repository.get_asset(sha256)
        if record is None:
            raise HTTPException(status_code=404, detail="Asset not found")
        path = (raw_root / record["storage_path"]).resolve()
        if not path.is_relative_to(raw_root) or not path.is_file():
            raise HTTPException(status_code=404, detail="Asset bytes not found")
        return FileResponse(path, media_type=record["media_type"], headers={"Content-Disposition": "inline"})

    @application.get("/lightbox/pages/{page_id}")
    def lightbox(request: Request, page_id: str, q: str | None = Query(default=None, max_length=200)):
        page = repository.get_page(page_id)
        if page is None:
            raise HTTPException(status_code=404, detail="Page not found")
        return templates.TemplateResponse(
            request=request,
            name="lightbox.html",
            context={"page": page, "highlighted_text": _highlight(page["text"], q), "query": q or ""},
        )

    @application.get("/corkboard/{corkboard_id}")
    def corkboard(request: Request, corkboard_id: str):
        if corkboard_service is None:
            raise HTTPException(status_code=404, detail="Corkboard not found")
        board = corkboard_service.get_corkboard(corkboard_id)
        if board is None:
            raise HTTPException(status_code=404, detail="Corkboard not found")
        return templates.TemplateResponse(
            request=request,
            name="corkboard.html",
            context={"board": board},
        )

    def _investigation_or_404(callback):
        try:
            return callback()
        except InvestigationNotFoundError as error:
            raise HTTPException(status_code=404, detail=error.args[0]) from error

    @application.get("/")
    def cases_home(request: Request):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Investigation Spine is not configured")
        working_cases = []
        for case in investigation_service.list_cases(limit=50):
            brief = investigation_service.get_case_brief(case["id"])
            if not brief["most_active_threads"] and not brief["needs_you"]:
                continue
            working_cases.append(
                {
                    **case,
                    "active_threads": brief["most_active_threads"],
                    "needs_you": brief["needs_you"],
                }
            )
        return templates.TemplateResponse(
            request=request,
            name="cases_home.html",
            context={"working_cases": working_cases},
        )

    @application.get("/cases/new")
    def new_case(request: Request):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Investigation Spine is not configured")
        return templates.TemplateResponse(
            request=request,
            name="case_new.html",
            context={},
        )

    @application.get("/cases/{case_id}")
    def case_brief(request: Request, case_id: str):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Case Brief is not configured")
        brief = _investigation_or_404(lambda: investigation_service.get_case_brief(case_id))
        corkboards = corkboard_service.list_corkboards(case_id) if corkboard_service is not None else []
        return templates.TemplateResponse(
            request=request,
            name="case_brief.html",
            context={"brief": brief, "corkboards": corkboards},
        )

    @application.get("/cases/{case_id}/threads")
    def case_threads(request: Request, case_id: str):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Threads are not configured")
        case = _investigation_or_404(lambda: investigation_service.get_case(case_id))
        threads = _investigation_or_404(lambda: investigation_service.list_threads(case_id, limit=200))
        sections = _investigation_or_404(lambda: investigation_service.list_sections(case_id))
        return templates.TemplateResponse(
            request=request,
            name="case_threads.html",
            context={"case": case, "threads": threads, "sections": sections},
        )

    @application.get("/threads/{thread_id}")
    def thread_detail(request: Request, thread_id: str):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Threads are not configured")
        thread = _investigation_or_404(lambda: investigation_service.get_thread(thread_id))
        case = _investigation_or_404(lambda: investigation_service.get_case(thread["case_id"]))
        threads = _investigation_or_404(lambda: investigation_service.list_threads(thread["case_id"], limit=200))
        sections = _investigation_or_404(lambda: investigation_service.list_sections(thread["case_id"]))
        return templates.TemplateResponse(
            request=request,
            name="thread_detail.html",
            context={"thread": thread, "case": case, "threads": threads, "sections": sections},
        )

    @application.get("/findings/{finding_id}/lineage")
    def finding_lineage(request: Request, finding_id: str):
        if investigation_service is None:
            raise HTTPException(status_code=404, detail="Finding lineage is not configured")
        lineage = _investigation_or_404(
            lambda: investigation_service.get_finding_contributions(finding_id, include_withdrawn=True)
        )
        case = _investigation_or_404(lambda: investigation_service.get_case(lineage["finding"]["case_id"]))
        return templates.TemplateResponse(
            request=request,
            name="finding_lineage.html",
            context={"case": case, "lineage": lineage},
        )

    return application


_settings = get_settings()
_database = Database(_settings.database_url)
_repository = Repository(_database, base_url=_settings.base_url)
_compounds = CaseCompoundsService(_database, _repository, findings_dir=_settings.findings_dir)
_operations = JobQueue(_database)
_investigations = InvestigationService(_database, _repository, operations=_operations)
_ocr_profile = OcrProfile(
    language=_settings.ocr_language,
    timeout_seconds=_settings.ocr_timeout_seconds,
    render_dpi=_settings.ocr_render_dpi,
    min_confidence=_settings.ocr_min_confidence,
)
app = create_app(
    _repository,
    raw_dir=_settings.raw_dir,
    corkboard_service=CorkboardService(_database, _repository),
    compounds_service=_compounds,
    operations=_operations,
    ocr_profile=_ocr_profile,
    investigation_service=_investigations,
)
