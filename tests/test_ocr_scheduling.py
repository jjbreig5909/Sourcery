import hashlib
from datetime import datetime, timezone

import pymupdf as fitz
from sqlalchemy import select

from sourcery.extract import PdfExtractor
from sourcery.jobs import JobQueue
from sourcery.models import Job, Page, Passage, ProcessingRun
from sourcery.ocr import OcrProfile
from sourcery.repository import Repository


def _pdf(path, *, text="", rasterize=False):
    document = fitz.open()
    page = document.new_page(width=612, height=792)
    if text:
        page.insert_textbox(fitz.Rect(72, 72, 540, 720), text, fontsize=12)
    if rasterize:
        pixmap = page.get_pixmap(dpi=150, colorspace=fitz.csGRAY)
        raster = fitz.open()
        target = raster.new_page(width=612, height=792)
        target.insert_image(target.rect, stream=pixmap.tobytes("png"))
        raster.save(path)
        raster.close()
    else:
        document.save(path)
    document.close()
    return path


def _seed_document(repository, raw_dir, *, name, text="", rasterize=False):
    staging_path = raw_dir / f"{name}.pdf"
    _pdf(staging_path, text=text, rasterize=rasterize)
    body = staging_path.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    storage_path = f"sha256/{digest[:2]}/{digest[2:4]}/{digest}.pdf"
    asset_path = raw_dir / storage_path
    asset_path.parent.mkdir(parents=True, exist_ok=True)
    staging_path.replace(asset_path)
    case = repository.create_case(
        name=f"{name} case",
        purpose="Exercise native extraction and OCR scheduling.",
        research_questions=[],
        source_policy={},
    )
    source = repository.create_source(
        case_id=case["id"],
        name=f"{name} source",
        publisher="Test publisher",
        source_page_url=f"https://example.test/{name}",
    )
    capture_id = repository.start_capture(
        case_id=case["id"],
        source_id=source["id"],
        url=f"https://example.test/{name}.pdf",
        referrer=source["source_page_url"],
        collector="test",
    )
    document_id, _deduplicated = repository.complete_capture_with_document(
        case_id=case["id"],
        source_id=source["id"],
        capture_id=capture_id,
        sha256=digest,
        byte_size=len(body),
        media_type="application/pdf",
        storage_path=storage_path,
        title=f"{name} document",
        http_status=200,
        response_metadata={},
    )
    return case, source, document_id


def job_rows(database, *, case_id, kind):
    with database.session() as session:
        jobs = session.scalars(
            select(Job)
            .where(Job.case_id == case_id, Job.kind == kind)
            .order_by(Job.created_at, Job.id)
        ).all()
        return [{
            "id": job.id,
            "idempotency_key": job.idempotency_key,
            "state": job.state,
            "priority": job.priority,
            "payload": job.payload,
        } for job in jobs]


def _extractor(repository, database, raw_dir, *, profile=None):
    return PdfExtractor(
        repository,
        raw_dir=raw_dir,
        queue=JobQueue(database),
        ocr_profile=profile or OcrProfile(),
    )


def test_scan_enqueues_one_profile_keyed_job(database, tmp_path):
    repository = Repository(database)
    case, _source, document_id = _seed_document(
        repository,
        tmp_path,
        name="scan",
        text="Scanned evidence " * 20,
        rasterize=True,
    )
    extractor = _extractor(repository, database, tmp_path)

    extractor.extract_document(document_id)
    extractor.extract_document(document_id)

    page = repository.get_document(document_id)["pages"][0]
    jobs = job_rows(database, case_id=case["id"], kind="ocr_page")
    assert page["quality_status"] == "ocr_pending"
    assert len(jobs) == 1
    assert jobs[0]["idempotency_key"] == f"ocr:{page['id']}:{OcrProfile().profile_hash}"
    assert jobs[0]["priority"] == 20
    assert jobs[0]["payload"] == {
        "page_id": page["id"],
        "profile_hash": OcrProfile().profile_hash,
        "reason": "suspect_embedded_text",
    }


def test_blank_page_does_not_enqueue_ocr(database, tmp_path):
    repository = Repository(database)
    case, _source, document_id = _seed_document(repository, tmp_path, name="blank")

    _extractor(repository, database, tmp_path).extract_document(document_id)

    page = repository.get_document(document_id)["pages"][0]
    assert page["quality_status"] == "blank"
    assert job_rows(database, case_id=case["id"], kind="ocr_page") == []


def test_native_reextract_preserves_accepted_ocr_projection(database, tmp_path):
    repository = Repository(database)
    _case, _source, document_id = _seed_document(
        repository,
        tmp_path,
        name="accepted",
        text="Born digital evidence " * 20,
    )
    extractor = _extractor(repository, database, tmp_path)
    extractor.extract_document(document_id)
    page_id = repository.get_document(document_id)["pages"][0]["id"]
    accepted_text = "Accepted OCR projection remains searchable."
    with database.session() as session:
        page = session.get(Page, page_id)
        page.ocr_text = accepted_text
        page.text = accepted_text
        page.search_text_source = "ocr"
        page.quality_status = "ocr_searchable"
        page.char_count = len(accepted_text)
        session.query(Passage).filter(Passage.page_id == page_id).update({Passage.text: accepted_text})

    extractor.extract_document(document_id)

    page = repository.get_page(page_id)
    assert page["id"] == page_id
    assert page["ocr_text"] == accepted_text
    assert page["text"] == accepted_text
    assert page["search_text_source"] == "ocr"
    assert page["quality_status"] == "ocr_searchable"
    assert repository.search_exact(
        case_id=page["case_id"], phrase="Accepted OCR projection", limit=5
    )[0]["page_id"] == page_id


def test_quarantined_ocr_requeues_only_for_a_different_profile(database, tmp_path):
    repository = Repository(database)
    case, _source, document_id = _seed_document(
        repository,
        tmp_path,
        name="quarantine",
        text="Scanned evidence " * 20,
        rasterize=True,
    )
    first_profile = OcrProfile()
    first_extractor = _extractor(repository, database, tmp_path, profile=first_profile)
    first_extractor.extract_document(document_id)
    page_id = repository.get_document(document_id)["pages"][0]["id"]
    with database.session() as session:
        page = session.get(Page, page_id)
        page.ocr_text = "Weak quarantined layer"
        page.quality_status = "ocr_quarantined"
        page.search_text_source = "none"
        session.add(ProcessingRun(
            id="run_quarantined_profile",
            document_id=document_id,
            page_id=page_id,
            tool="tesseract",
            version="5.5.0",
            configuration={"profile_hash": first_profile.profile_hash},
            metrics={},
            artifacts={},
            outcome="succeeded",
            warnings=["ocr_low_confidence"],
            completed_at=datetime.now(timezone.utc),
        ))

    first_extractor.extract_document(document_id)
    assert repository.get_page(page_id)["ocr_text"] == "Weak quarantined layer"
    assert len(job_rows(database, case_id=case["id"], kind="ocr_page")) == 1

    second_profile = OcrProfile(min_confidence=76.0)
    _extractor(repository, database, tmp_path, profile=second_profile).extract_document(document_id)

    jobs = job_rows(database, case_id=case["id"], kind="ocr_page")
    assert len(jobs) == 2
    assert jobs[-1]["idempotency_key"] == f"ocr:{page_id}:{second_profile.profile_hash}"


def test_force_request_id_creates_distinct_ocr_job(database, tmp_path):
    repository = Repository(database)
    case, source, document_id = _seed_document(
        repository,
        tmp_path,
        name="forced",
        text="Scanned evidence " * 20,
        rasterize=True,
    )
    _extractor(repository, database, tmp_path).extract_document(document_id)
    page_id = repository.get_document(document_id)["pages"][0]["id"]
    queue = JobQueue(database)

    forced = queue.enqueue_ocr_page(
        page_id=page_id,
        case_id=case["id"],
        source_id=source["id"],
        profile_hash=OcrProfile().profile_hash,
        reason="Explicit review request",
        priority=90,
        force_request_id="request-fixture",
    )

    assert forced["idempotency_key"] == f"ocr:{page_id}:request-fixture"
    assert forced["priority"] == 90
    assert len(job_rows(database, case_id=case["id"], kind="ocr_page")) == 2


def test_reclassify_case_preserves_ids_and_reports_job_reuse(database, tmp_path):
    repository = Repository(database)
    case, _source, document_id = _seed_document(
        repository,
        tmp_path,
        name="reclassify",
        text="Scanned evidence " * 20,
        rasterize=True,
    )
    extractor = _extractor(repository, database, tmp_path)
    extractor.extract_document(document_id)
    page_id = repository.get_document(document_id)["pages"][0]["id"]

    without_jobs = extractor.reclassify_case(case["id"], enqueue_ocr=False)
    with_jobs = extractor.reclassify_case(case["id"], enqueue_ocr=True)

    assert repository.get_document(document_id)["pages"][0]["id"] == page_id
    assert without_jobs["previous_status_counts"] == {"ocr_pending": 1}
    assert without_jobs["new_status_counts"] == {"ocr_pending": 1}
    assert without_jobs["jobs"] == {"created": 0, "reused": 0}
    assert with_jobs["jobs"] == {"created": 0, "reused": 1}
