import html
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from sourcery.config import get_settings
from sourcery.database import Database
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


def create_app(repository, *, raw_dir):
    application = FastAPI(title="Sourcery", version="0.1.0")
    raw_root = Path(raw_dir).resolve()
    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
    application.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")

    @application.get("/healthz")
    def healthz():
        return {"status": "ok"}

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

    return application


_settings = get_settings()
app = create_app(
    Repository(Database(_settings.database_url), base_url=_settings.base_url),
    raw_dir=_settings.raw_dir,
)
