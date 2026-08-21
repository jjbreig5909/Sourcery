# Sourcery current-state assessment

**Audit basis:** `docs/PRODUCT_CONSTITUTION.md`, `docs/VISION.md`,
`docs/ROADMAP.md`, the accepted M1 specification and ADRs, and the checked-out
implementation on branch `reboot/investigative-system` on 2026-08-21. This is
an implementation assessment, not a plan or a statement of production health.
In particular, `sourcery-final-prd.md` is useful design history but is not
treated as evidence that a feature exists.

## Executive assessment

Sourcery is a sound foundation for the new investigative-system vision, but it
is a **narrow, document-first evidence engine**, not yet the generalized
investigation platform described by `docs/VISION.md`.

The foundation is worth preserving because the hard integrity work already
exists: immutable hash-addressed source files; a distinct acquisition receipt;
page-scoped searchable text; page-level OCR quality and receipts; provenance
inspection; canonical, cited Findings; durable PostgreSQL jobs; and a
Corkboard where hypotheses cannot silently become evidence. These are direct
implementations of the Constitution's evidence-before-narrative, provenance,
attribution, scoped-absence, and cheap-hypotheses principles.

M1 adds a deliberately narrow, additive investigation spine: title-only Case
creation remains compatible with legacy full Case creation; Cases can now hold
Sections and first-class Threads; Threads hold append-only state history,
versioned immutable Current Reads, same-Case Page/Finding references, typed
relations, Resolutions, and Finding contribution lineage. A small Case Brief
and server-rendered Case/Thread views make that spine usable without replacing
Lightbox or Corkboard. The M1 browser layer now lets a normal investigator
start a Thread, append a Current Read, make a genuine Waiting request or resume
Active work, mark or reopen a Thread, accept a reference-backed Resolution,
organize Sections and Thread connections, record Finding lineage, and inspect
the preserved histories. The root page shows Cases with Active or Waiting work;
the Case Brief remains an orientation surface rather than an administration
dashboard. These forms are thin clients of the M1 HTTP/service contracts, not
a second browser rule engine. It is a structured work layer around existing
evidence, not a replacement for the evidence kernel.

The gap is equally important. The code accepts and processes PDFs, polls one
Federal Register connector, and exposes bounded corpus operations to an MCP
client. It has no generalized `EvidenceArtifact`, Observation, Claim, Lead,
ResearchQuestion, ResearchRun, external-tool invocation receipt, web archive,
research planner, agent-memory ledger, worker capability model, or broader
application shell. The appropriate posture is therefore: preserve the evidence
kernel and operational simplicity; evolve outward through additive models and
adapters rather than reinterpreting today's document tables as a complete
investigative ontology.

## Current architecture

### Runtime topology and deployment

`docker-compose.yml` defines three services from one Python image:

```text
browser ──HTTP──> FastAPI (`sourcery`) ──> Lightbox / Corkboard / Case Brief / JSON API
agent ──stdio──> MCP `sourcery.mcp_server` ─> Librarian service boundary
                                         │
worker ──leases──> PostgreSQL 16 <───────┘
   │                     │
   ├─ approved HTTP PDF intake             ├─ system of record
   ├─ pypdf / PyMuPDF extraction           ├─ PostgreSQL FTS + trigram
   └─ Tesseract page OCR                   └─ durable job queue and receipts

raw `/data/raw`          derived `/data/derived`        Findings `/data/findings`
immutable SHA-256 PDFs   OCR text/TSV/JSON receipts     canonical Markdown
```

`Dockerfile` installs Python 3.12 plus `tesseract-ocr`; `sourcery` serves
FastAPI on port 8777 and the separate `worker` runs migrations and
`sourcery.cli worker`. The worker is deliberately limited in
`docker-compose.yml` to 2 CPU, 2 GiB memory, and 256 PIDs. PostgreSQL has no
host port. The compose file mounts source and tests read-only for development,
and raw/derived/Findings as data volumes.

The live deployment described in `README.md` is intentionally simple:
Compose Manager builds from `/mnt/cache/sourcery-hot/project`, PostgreSQL is on
the NVMe-backed `sourcery-hot` share, and immutable raw Assets, durable derived
OCR, Findings, and backups are on parity-backed `/mnt/disk9/sourcery`. The
Unraid share templates in `unraid/sourcery-hot.cfg` and `unraid/sourcery.cfg`
preserve a 100 GiB floor and make the shares private. The service is LAN-only;
the worker and database are not published.

### Major modules

- `src/sourcery/intake.py` is the current Docarr-like intake path. It permits
  an approved host, streams a PDF with a byte cap, requires both PDF content
  type and magic bytes, hashes it, atomically publishes it read-only, and
  records success or failure in a Capture.
- `src/sourcery/extract.py`, `quality.py`, `ocr.py`, and
  `ocr_artifacts.py` are the current Papermill-like processing path. Native
  extraction uses `pypdf`; PyMuPDF cross-checks page count and renders one
  candidate page for CPU Tesseract; the quality classifier drives selective
  OCR; derived OCR files have canonical hash receipts.
- `src/sourcery/repository.py` is the central persistence/read projection
  layer. It owns acquisition completion, extraction/OCR persistence,
  provenance, page/document projections, coverage, PostgreSQL search, the
  Finding cache, and backward-compatible Case creation.
- `src/sourcery/investigations.py` is the M1 transaction boundary for Case
  Sections, Threads, Current Reads, Thread relations and state history,
  Resolutions, Finding contribution lineage, and Case Brief projection.
  `investigation_routes.py` exposes the matching narrow HTTP API.
- `src/sourcery/jobs.py` and `worker.py` implement polling, durable leasing,
  retries, page OCR, feed ingestion, Thread Watch rechecks, and Scout jobs.
- `src/sourcery/findings.py`, `compounds.py`, `case_compounds.py`,
  `thread_watch.py`, and `edge_review.py` handle the research-output and
  compounding layer: Findings, reviewed entity concepts, document genealogy,
  source-diversity indicators, timeline search, rechecks, and watch receipts.
- `src/sourcery/corkboard.py` and `corkboard_routes.py` provide the
  evidence-aware visual-workspace data and HTTP operations.
- `src/sourcery/librarian.py` is the policy/bounds facade for agents;
  `mcp_server.py` turns it into a stdio MCP server. It is not a generic agent
  runtime.
- `src/sourcery/scout.py` and `federal_register.py` contain a very specific,
  approval-gated Federal Register collection scout and feed connector.

### Database responsibilities and storage model

PostgreSQL is the operational system of record for cases, Sections, Threads,
sources, captures, Assets, documents, pages, passages, process runs, jobs,
visual-workspace state, review ledgers, watches, Scout proposals, and a
searchable cache of Findings. M1's Thread Current Reads, relations, state
history, Resolutions, and Finding contributions are separate additive ledgers;
they do not alter legacy evidence or Finding tables. PostgreSQL uses native
full-text vectors with GIN indexes and a trigram index on passage text; it does
not use Redis, Celery, Kafka, a vector database, or an external search service.
Alembic histories live in
`src/sourcery/migrations/versions/0001_m0_schema.py` through
`0011_m1_investigation_spine.py`.

The filesystem is intentionally part of the model, not an incidental cache:

- `/data/raw/sha256/aa/bb/<digest>.pdf` is immutable original evidence. It is
  atomically moved into place and chmod'd `0444` by `intake.py`.
- `/data/derived/...` holds rebuildable but durable OCR `text.txt`,
  `words.tsv`, and canonical `receipt.json`; mismatched pre-existing bytes
  fail closed in `ocr_artifacts.py`.
- `/data/findings/cases/<case-slug>/findings/<finding-id>.md` is the canonical
  human-readable Finding. `findings.py` writes it atomically; the `findings`
  table is a queryable projection of the file.

### Job model

`Job` is a generic envelope with `kind`, JSON payload/result, idempotency key,
priority, availability time, attempts, lease ownership, and terminal receipt.
`JobQueue.claim()` uses PostgreSQL locking with `SKIP LOCKED`; expired leases
are reclaimed, failures back off exponentially, and completed/failed records
remain. Known dispatch kinds in `worker.py` are Federal Register poll/ingest,
Federal Register Scout, OCR page processing, and Thread Watch rechecks.

This is a durable queue, not a generalized scheduler: there is no heartbeat or
lease extension during long work, worker registration/capability matching,
resource reservation, workflow graph, cancellation protocol, or distributed
artifact exchange.

### MCP surface

`src/sourcery/mcp_server.py` registers a bounded stdio MCP called **Sourcery
Librarian**. It exposes Case listing/creation, coverage and pulse, lexical and
exact search, document/page/context/provenance reads, OCR reprocessing,
collection-proposal reads, Finding creation, Corkboard creation/pinning/thread
operations, watches, Finding recheck proposals, compound-research operations,
and edge-review proposal/read operations. M1 adds Case Brief, Thread,
Current-Read, structural relation, and Finding-contribution operations.
Search and evidence-bearing returns are marked `content_is_untrusted_evidence`,
limited (normally at 50), and include coverage qualification for absence
language.

MCP is a carefully bounded corpus-and-reasoning facade. It has no tool
registry, generic outbound invocation, credentials broker, research-plan API,
agent session, memory store, or authorization identity. It can create some
domain objects, but it cannot approve Scout proposals or directly apply
reviewed edge/Finding changes. M1 intentionally leaves Resolution acceptance,
reopening, and arbitrary Thread-state transitions off this transport surface;
that is not an authorization or security boundary. Resolution acceptance is a
direct HTTP/UI workflow with attribution strings only, while authenticated
Authority Decisions remain deferred.

### Web surfaces

FastAPI routes in `src/sourcery/web.py` provide `/healthz`, case Pulse and
coverage JSON, exact Page JSON, whitelisted original Asset delivery, a
server-rendered Lightbox, a server-rendered Corkboard, a working-Case home, and
M1 Case Brief / Case-Thread / Thread-detail / Finding-lineage pages.
`investigation_routes.py` adds scoped Case, Section, Thread, Current-Read,
relation, state-history, Resolution, reopen, and Finding-contribution
endpoints. The browser forms call those existing routes, reload their durable
projection after a write, and leave transition and evidence rules in
`InvestigationService`. The small mutation API in
`corkboard_routes.py` continues to handle pinning, layout, hypothesis creation,
bounded Pull-the-Thread searches, and human acceptance/rejection of edge and
Finding review proposals.

`templates/lightbox.html` plus `static/lightbox.css` and `lightbox-pin.js`
show the original PDF beside extracted text, source/acquisition/processing
receipts, quality warnings, neighboring pages, and a pin-to-existing-board
control. It relies on the browser's PDF renderer, not a page-image or region
annotation system.

`templates/corkboard.html` plus `static/corkboard.css` and `corkboard.js`
render cards, red-string/dashed/solid/snipped edges, a proof drawer, receipt
history, review controls, and bounded Pull-the-Thread forms. JavaScript adds
drag/keyboard positioning and reload-after-write behavior. It is a focused
server-rendered page, not a multi-view application shell.

### Current external integrations

The implemented integrations are HTTP PDF acquisition through `httpx`, the
Federal Register documents API and GovInfo PDFs through
`federal_register.py`, Tesseract, `pypdf`, PyMuPDF, PostgreSQL, browser PDF
rendering, filesystem storage, and an MCP host over stdio. There is no model
provider, Ollama call, browser automation, web archive/WARC writer, search
engine API, court/SEC/archive connector, vector service, identity service, or
cloud worker integration in the application dependencies or compose topology.

## Current domain model

The current model in `src/sourcery/models.py` is consistent and useful, but
its canonical concepts need to be separated from its document-processing and
visual-workspace projections.

| Concept | What exists today | Classification |
|---|---|---|
| `Case` | Bounded investigation with title/name, purpose, JSON research questions, and source policy; title-only creation defaults the latter fields safely. | Canonical organizing concept; its questions should become first-class if they need history/status/relationships. |
| `CaseSection` | Optional ordered Case-local organization for Threads. | Additive M1 work projection; it does not reinterpret legacy Case questions. |
| `Thread` | First-class Case-local inquiry with a current state and optional Section/parent. | Additive investigation spine; distinct from legacy Thread Pulls and Thread Watches. |
| `ThreadRelation` | Typed directed cross-Thread relation with retirement metadata. | Additive explicit relationship ledger; same-Case and hierarchy rules fail closed. |
| `ThreadCurrentRead` / refs | Append-only, versioned assessment snapshots with same-Case Page/Finding references and retained Finding hash/timestamp. | Immutable work-state record; narrow linkage around rather than mutation of legacy evidence. |
| `ThreadStateChange` | Append-oriented transition history, beginning with `NULL → active`. | M1 work history; `waiting` is independent of Jobs, Pulls, and Watches. |
| `Resolution` | Accepted Thread conclusion tied to a specific Current Read, with reopen and supersession history. | Direct UI/HTTP workflow record; `accepted_by` is attribution, not authenticated authority. |
| `FindingContribution` | Separate linkage from a Thread/Resolution to an existing Finding, with withdrawal history. | Additive lineage; never rewrites canonical Finding Markdown or citations. |
| `Source` | Case-scoped origin/distribution metadata. | Canonical provenance concept, but its source-type and trust/constraint vocabulary is thin. |
| `Capture` | One timestamped HTTP acquisition attempt, metadata, collector, result/error. | Canonical provenance receipt, currently URL/PDF-centric. |
| `Asset` | Deduplicated SHA-256 bytes with media type and relative storage path. | Canonical immutable-byte concept; broader than PDF in schema but PDF-only in intake. |
| `Document` | Case-local logical PDF record for one Capture/Asset, title/date/status/page count. | Current canonical document projection; too narrow to be the universal evidence root. |
| `Page` / `Passage` | A PDF page and its one page-sized searchable retrieval unit. | Implementation-specific document projections, valuable for citation. |
| `ProcessingRun` | Tool/version/configuration/metrics/artifacts/outcome receipt for a Document or Page. | Canonical processing receipt pattern, but target and artifact types are document/page constrained. |
| `Finding` | Cited, coverage-qualified Markdown conclusion plus PostgreSQL cache. | Canonical research output; an excellent preserve. |
| `Entity` | Typed, manually curated Case-local identity. | Canonical in scope, but not evidence-linked entity resolution. |
| Concepts / aliases | Cross-Case `EntityConcept`, alias, and member ledgers. | Conservative implementation of reviewed identity grouping; candidate for richer resolution provenance. |
| `Corkboard` / cards / edges | Case workspace; cards target exactly one Page or Entity; edges have guarded epistemic state/style. | Canonical investigative-workspace concepts, currently constrained projections. |
| Edge / Finding evidence refs | Exact page excerpt, role (`supporting`, `contradicting`, `limiting`), note, proposal and decision history. | Canonical evidence-reference pattern, duplicated in two specialized ledgers. |
| `ThreadPull` | Bounded database searches tied to a Corkboard edge. | Useful research-action receipt; not a general research run. |
| `ThreadWatch` / run | One query configuration per edge and immutable results for each triggering document. | Useful passive-research projection, not a general subscription/standing question model. |
| `SourceFeed` | One approved recurring connector configuration per Source. | Connector-specific operational projection. |
| `SourceScoutWatch` / `CollectionProposal` | Scheduled metadata-only Federal Register discovery and human-gated Case/feed materialization. | Valuable approval pattern, but an explicitly Federal Register-specific projection. |
| `Job` | Generic durable execution envelope. | Canonical infrastructure primitive, not yet a research-domain record. |

Important relationship chain today is:

```text
Case -> Source -> Capture -> Asset <- Document -> Page -> Passage
                                     \              \-> ProcessingRun
                                      \-> Finding (canonical Markdown + cited Page IDs)

Case -> Corkboard -> Card(Page|Entity) -> Edge -> proposal -> Page evidence refs -> decision
Edge -> ThreadPull / ThreadWatch -> ThreadWatchRun(Document-scoped result receipt)

Case -> CaseSection -> Thread -> ThreadCurrentRead -> Page / Finding references
                               |-> ThreadStateChange -> Resolution -> FindingContribution -> Finding
                               |-> ThreadRelation -> Thread
```

The `Document` and `Page` paths are strong for PDFs. A future generalized
evidence model should retain their stable identifiers and precise citations
rather than collapse a page into anonymous graph text.

## Proven capabilities

The following are implemented and have direct test coverage; they are not PRD
aspirations.

- **Approved PDF intake, immutable evidence, and provenance.**
  `intake.py` records a Capture before network work, validates host/type/size,
  atomically stores hash-addressed read-only bytes, and preserves failures.
  `repository.py` returns the Source/Capture/Asset chain. Migration
  `0001_m0_schema.py` created the foundational tables. See
  `tests/test_intake.py`, `tests/test_manifest.py`, and
  `tests/test_librarian.py`.
- **Native PDF extraction and page-level lexical retrieval.**
  `extract.py` cross-checks pypdf/PyMuPDF page count and persists Page/Passage
  projections; `repository.py` provides FTS, exact phrase, and trigram fallback
  with page and Lightbox links. See `tests/test_extraction_search.py` and the
  `search`, `search_exact`, `get_page`, and `get_passage_context` MCP tools.
- **Selective OCR with preserved originals and verified derived receipts.**
  `quality.py`, `ocr.py`, `ocr_artifacts.py`, `worker.py`, and migration
  `0007_selective_ocr.py` provide seven explicit page states, page-level jobs,
  profile-keyed retries, OCR confidence/quarantine, and hash-checked text/TSV
  receipts. `scripts/verify-selective-ocr.py` is a bounded exact-page
  verifier. See `tests/test_ocr*.py`, `tests/test_quality.py`, and
  `tests/test_selective_ocr_verifier.py`.
- **Coverage-aware operations.** `repository.get_case_coverage()` and
  `JobQueue.get_case_pulse()` distinguish searchable, pending, quarantined,
  failed, blank, and unclassified pages; they expose workload/failure status
  without source payloads. See `tests/test_ocr_coverage.py`,
  `tests/test_pulse.py`, `/api/cases/{case_id}/coverage`,
  `/api/cases/{case_id}/pulse`, and their MCP counterparts.
- **Durable leased work.** `jobs.py` implements idempotency, priority,
  `SKIP LOCKED` claiming, expiry recovery, bounded retries, and persistent
  completion/failure receipts. `worker.py` dispatches concrete job kinds. See
  `tests/test_jobs.py`, `tests/test_worker.py`, and
  `tests/test_ocr_worker.py`.
- **One production-grade approved feed.** `feeds.py` and
  `federal_register.py` validate and traverse the official Federal Register
  API cursor, constrain PDF hosts, bound results, and enqueue idempotent
  ingestion. See `tests/test_feeds.py`, `tests/test_federal_register.py`, and
  `cases/federal-register-2025/seed.json`.
- **Canonical Findings and controlled rechecks.** `findings.py` writes atomic
  citation-validated Markdown before caching it; `compounds.py` records a
  stale-safe recheck proposal and browser-gated accept/reject decision. See
  `tests/test_findings.py`, `tests/test_compounds_service.py`,
  `tests/test_finding_recheck_api.py`, and MCP `create_finding`,
  `propose_finding_recheck`, `get_finding_recheck`.
- **M1 Investigation Spine.** Migration `0011_m1_investigation_spine.py`
  adds eight tables without changing or backfilling legacy rows. The
  `InvestigationService` provides Case Sections, first-class Thread hierarchy
  and typed relations, append-only state history, immutable versioned Current
  Reads with same-Case Page/Finding references, Resolution reopen/supersession,
  Finding contribution lineage, and on-demand Case Briefs. FastAPI and the
  server-rendered Case/Thread views provide the human workflow; Librarian/MCP
  exposes the defined read/structural operations only. Resolution acceptance is
  intentionally direct HTTP/UI workflow with attributed actor strings, not an
  authenticated authority decision. `scripts/verify-m1-investigation-spine.py`
  is read-only against an existing Case by default; its explicit write opt-in
  requires a separately named `m1-disposable-*` or `m1-verification-*` Case
  and rejects the Federal Register control Case. See
  `tests/test_m1_investigations.py`, `tests/test_m1_http.py`,
  `tests/test_m1_browser.py`, `tests/test_m1_verifier.py`,
  `tests/test_ocr_schema.py`, and
  `tests/test_mcp_server.py`.
- **Evidence-aware Corkboard.** `corkboard.py` makes new browser/agent
  connections hypotheses, persists positions, bounds Pull-the-Thread, requires
  exact page excerpts for stronger proposed edge states, and keeps proposal /
  decision history. Migrations `0002_corkboard_stretch.py` through
  `0004_edge_review.py` persist these constraints. See
  `tests/test_corkboard*.py`, `tests/test_edge_review*.py`, and the
  Corkboard HTTP routes.
- **Case compounding primitives.** `case_compounds.py` supplies conservative
  normalization, observations-only document comparison, source-diversity
  indicators, and dated/unknown timeline separation; `compounds.py` persists
  reviewed cross-Case concepts, aliases, members, and document genealogy.
  Migration `0009_case_compounds.py` records the ledgers. See
  `tests/test_case_compounds.py` and `tests/test_compounds_service.py`.
- **Passive bounded corpus rechecks.** `thread_watch.py` stores one watch per
  edge and writes a per-trigger-document outcome without mutating the edge;
  the worker queues rechecks after new ingestion. Migration
  `0008_thread_watch.py` makes the receipts durable. See
  `tests/test_thread_watch.py` and `tests/test_worker.py`.
- **Human-gated collection Scout.** `scout.py` validates a very bounded,
  metadata-only later-2025 Federal Register Presidential Documents watch;
  acceptance atomically creates the Case/Source/Feed and rejection creates no
  Case. Migration `0010_collection_scout.py` persists this. See
  `tests/test_scout.py`, `tests/test_collection_scout.py`, and
  `cases/federal-register-presidential-documents-2025/scout.json`.
- **A usable, narrow human/agent interface.** `web.py`, the two Jinja
  templates, and `mcp_server.py` expose exact original evidence and bounded
  actions. Lightbox and Corkboard behavior are covered by
  `tests/test_lightbox.py`, `tests/test_corkboard_web.py`, and
  `tests/test_mcp_server.py`; `scripts/mcp-smoke.py` is an end-to-end MCP
  transport smoke script.

The repository contains 214 named pytest functions (with parametrization and
fixtures yielding a larger run count). The 2026-08-21 M1 browser-interaction
pass ran the full suite in the project's Linux image against an isolated
disposable PostgreSQL test database: **289 passed, 1 warning**.
It includes concurrent reciprocal hierarchy updates through independent
connections, populated-0010 migration/downgrade assurance, the Federal
Register Case-to-Lightbox flow, and a read-only default control-Case verifier.
This is regression evidence for the checked-out code, not a statement that a
deployed production service has been exercised.

## Architectural strengths

- **Immutable evidence is real, not rhetorical.** Intake retains each capture
  attempt, identifies Asset bytes by SHA-256, publishes atomically, makes
  originals read-only, and deduplicates Assets without discarding the
  Case/Capture/Document association.
- **Provenance reaches the user surface.** `inspect_provenance`, `get_page`,
  Lightbox, and Findings show acquisition URL/time, source metadata, asset hash,
  page, and processing lineage. This is exactly the Constitution's principle
  that receipts are product, not debug residue.
- **Page-level citation is protected.** Pages are immutable in identity across
  re-extraction, Passages point back to Page and Document, citations are
  case-validated, and a stronger Corkboard change verifies the supplied excerpt
  exists on its Page. This is unusually strong ground for future claims.
- **Processing receipts distinguish original from derivative.** OCR output is
  separately stored, profile/version/configuration/metrics are retained in
  `ProcessingRun`, and corrupt/reused artifacts fail closed. Do not turn
  derived AI/OCR text into a replacement for the source Asset.
- **PostgreSQL is a good center.** The relational constraints, JSON receipts,
  FTS, trigram fallback, transactional queue, and Alembic history offer a
  conventional, recoverable system without premature services.
- **Leased jobs are simple and durable.** The job schema survives worker loss,
  retries, and restarts while retaining receipts. It is a sound base for
  expansion, even though it is not yet a compute fabric.
- **Corkboard semantics resist overclaiming.** Hypothesis, inferred, evidenced,
  and snipped are database-constrained state/style pairs; promotions are
  proposal/decision operations with cited supporting/contradicting/limiting
  evidence and stale-version protection.
- **Findings preserve human-readable conclusions.** Markdown as the canonical
  narrative makes results portable, reviewable, Git-friendly, and not hostage
  to a future UI. The DB cache preserves searchability.
- **M1 preserves legacy evidence while making work legible.** Current Reads
  point narrowly at existing Pages/Findings and retain snapshot provenance;
  Resolution and contribution history live in new tables. This allows a Case
  to show its current picture without converting legacy research questions,
  Corkboard edges, Pulls, Watches, Jobs, or Finding content into M1 records.
- **Librarian is a useful agent boundary.** It caps responses, labels hostile
  source text as untrusted evidence, keeps query scope explicit, and makes
  consequential edge/Finding review separate from ordinary retrieval.
- **Tests encode epistemic behavior, not just happy paths.** The suite tests
  source-host drift, hostile metadata, stale proposals, ownership of job
  leases, OCR artifact tampering, coverage reconciliation, and search leakage
  from quarantined OCR. Preserve this style of testing.
- **Deployment remains legible.** One image, two process roles, PostgreSQL,
  three storage roots, and resource limits suit the Constitution's “boring
  infrastructure, magical experience” principle.

## Constraints and technical debt

### Evidence and research ontology

- **Document-centric rather than generalized evidence.** `Asset.media_type`
  is technically generic, but intake only permits PDFs; `Document` requires a
  Capture and Asset; `Page`, `Passage`, Lightbox, extraction, citation refs,
  and processing runs all assume a PDF page. A generalized
  `EvidenceArtifact` should eventually represent web snapshots, API responses,
  images, audio/video, datasets, rows, and manual notes while retaining
  Document/Page as a high-value specialization. Do not fake this by assigning
  non-PDF objects invented Page numbers.
- **No first-class Observation, Claim, Lead, ResearchQuestion, or ResearchRun.**
  Case questions are JSON strings, Finding has a `lead` status, ThreadPull and
  WatchRun are narrow receipts, and Corkboard Edge is a visual hypothesis.
  None can model an observation with attribution, a claim with a status and
  evidence graph, a lead with lifecycle, a revisable research question, or a
  multi-step run. This is the largest semantic gap with the Vision's
  investigative loop.
- **Research memory is partial.** Findings, ThreadPulls, ThreadWatchRuns,
  recheck proposals, jobs, and Scout proposals remember some activity; there
  is no cross-investigation ledger of attempted searches, rejected identities,
  unanswered questions, contradictions, operator corrections, or agent
  summaries. The Vision's compounding memory cannot be satisfied solely by
  search over Findings.
- **Entity resolution is deliberately conservative but incomplete.** Entities
  are manual Case-local records; concepts/aliases/manual membership are
  reviewed and collision-resistant, but there are no source mentions,
  candidate links, confidence, temporal identity assertions, resolution
  rationale/evidence refs, or merge/split history. Retain fail-closed behavior
  when expanding it.
- **Cross-source evidence is limited.** Document genealogy is manually
  recorded, duplicate Assets are deterministic, and source-independence only
  reports indicators. There is no general corroboration/contradiction model,
  common-origin graph, source reliability/evidence-quality model, or
  independence calculation for non-page artifacts.

### Acquisition and external capabilities

- **No generalized external-tool invocation.** The only outbound behaviors are
  intake HTTP and the Federal Register connector. There is no capability
  registry, invocation policy, request/response artifact, cost/rate-limit
  record, secret boundary, tool version, or provenance record for arbitrary
  MCP/API/browser/OSINT calls.
- **No generalized OSINT connector architecture.** `SourceFeed` is somewhat
  extensible in shape, but worker dispatch and validation are hard-coded to
  `federal_register`; `scout.py` requires exact Federal Register/GovInfo hosts,
  2025 date conditions, and Presidential Documents. It is a validated proof
  connector, not a template that can safely be declared general.
- **Web capture does not exist.** There is no HTML snapshot, WARC, DOM,
  screenshot, archive replay, change detection, or request-body capture. The
  current Capture records limited HTTP headers around PDF acquisition only.

### Autonomy and compute

- **No autonomous research planning.** The worker does mechanical dispatch;
  Pull-the-Thread runs up to five stored PostgreSQL queries. It neither forms
  subquestions nor chooses tools, weighs evidence, seeks contradiction, or
  decides bounded next work.
- **No persistent research-task model.** `Job` is a transport/execution record,
  not a user-intent task with objective, scope, budget, policy, checkpoints,
  plan revisions, outputs, or review transitions.
- **Not distributed-worker ready in the Vision sense.** `SKIP LOCKED` makes
  more than one process technically possible, but `worker.py` claims one job
  at a time, has no heartbeat, worker identity/capabilities, artifact
  handoff/upload protocol, placement/routing, interrupt/resume semantics, or
  shared-resource coordination.
- **No GPU/resource scheduler.** The only compute policy is Docker CPU/memory/
  PID caps and a CPU-only Tesseract path. There is no GPU inventory, priority
  arbitration with Plex/Ollama, pause/resume/cancellation, network/storage
  budgeting, or interactive-vs-background lane enforcement.

### Experience and safety

- **The server-rendered UI is intentionally narrow.** M1 now adds a working-
  Case home, Case Brief, Case Thread list/creation surface, Thread detail, and
  Finding-lineage view beside the credible Corkboard and Lightbox proof
  surfaces, but there is still no timeline, Sources/Artifacts view, research
  activity/task queue, question management, generalized navigation, responsive
  complex workflows, or generalized search. The reload-after-write JavaScript
  is appropriate for M1, but will constrain a richer agent/human collaborative
  shell.
- **Lightbox is PDF-only.** It has no evidence-region coordinates, image/audio/
  video/data viewer, HTML-snapshot display, annotation, multi-artifact compare,
  or side-by-side revision view.
- **Agent UX is tool-first rather than delegated-research-first.** M1 gives
  MCP bounded Case Brief/Thread/Current-Read structure but still requires the
  agent/user to select individual calls. It exposes no natural-language
  objective, research planner, generalized evidence bundle, or progressive
  delegation of next actions.
- **Safety has solid local controls but no policy framework.** Approved hosts,
  byte caps, source-as-untrusted labeling, bounded reads, and human review
  gates are real. Missing are authenticated identity/authorization, sensitive
  case classification, PII/retention rules, collection-budget review, external
  tool permissions, publication workflow, and auditable policy decisions.
  In particular, M1 Resolution acceptance is a UI/HTTP workflow with an
  attributed actor string, not an authenticated human-authority decision;
  withholding that operation from MCP is not a security boundary.

## Vision alignment matrix

| Subsystem | Verdict | Reason |
|---|---|---|
| Evidence/provenance chain | **KEEP** | Capture → immutable Asset → Document/Page → ProcessingRun and cited Findings already embody the Constitution. |
| PostgreSQL foundation | **KEEP** | It cleanly combines relational integrity, receipts, FTS, and leased work without extra infrastructure. |
| Asset storage | **EXTEND** | Hash-addressed immutable bytes are right; media classes and non-PDF artifact variants are missing. |
| Intake | **REFACTOR** | Preserve PDF intake guarantees, but separate generic capture/artifact admission from PDF-specific validation. |
| Extraction/OCR | **EXTEND** | Page-quality, receipts, and selective OCR are strong; add processors for new artifact types through adapters. |
| Search | **EXTEND** | PostgreSQL FTS/trigram is proven for pages; evolve projections/filters before adding semantic search. |
| Findings | **KEEP** | Canonical, cited Markdown is an excellent durable conclusion format; add richer linkage around it. |
| Entities | **REFACTOR** | Preserve conservative Concepts/Aliases; add mention, candidate, evidence, time, and resolution-review models. |
| Corkboard data model | **EXTEND** | Its epistemic edge/evidence semantics are worth retaining, but cards must target more than Page or Entity. |
| Corkboard UI | **REFACTOR** | Keep proof drawer and state language; replace the single-page interaction model as investigations grow. |
| Lightbox | **EXTEND** | Preserve source-plus-receipt orientation, then generalize viewer/adapters beyond PDFs and whole-page text. |
| Librarian MCP | **EXTEND** | It is a valuable bounded evidence facade; add generalized artifacts, questions, tasks, and capability receipts. |
| Jobs | **REFACTOR** | Preserve leases/idempotency/receipts; add task/run semantics, heartbeats, cancellation, and capability routing. |
| Scout | **REPLACE** | Keep approval-gated proposal principles, not Federal Register/2025/Presidential-Document assumptions. |
| Autonomous research | **NEW** | No planner, bounded delegation loop, contradiction seeking, or next-action engine exists. |
| OSINT integration | **NEW** | No generic connector/tool system or invocation provenance exists. |
| Research memory | **NEW** | Existing receipts are fragments, not the durable investigation-memory model in the Vision. |
| Distributed compute | **NEW** | Current job leasing is a prerequisite, not a worker pool or cooperative compute system. |
| Application shell | **EXTEND** | M1 adds a compact working-Case home, Case Brief, Thread surfaces, and progressive-disclosure controls beside Lightbox/Corkboard, but no full investigation shell or generalized navigation exists. |
| Agent UX | **REFACTOR** | M1 adds structural investigation tools, but MCP remains procedural and needs intent/task-oriented delegation without losing bounded reads. |
| Safety model | **EXTEND** | Keep host policy/untrusted-content/review gates; add consequence-graded authorization, data policy, and tool governance. |
| Tests | **KEEP** | Tests already enforce integrity and epistemic boundaries; expand fixtures/contracts alongside the new models. |
| Deployment | **KEEP** | One image, two roles, Postgres, separate storage roots, and resource caps remain proportionate. |

## Migration risk

Future schema work should be additive and preserve current exact identifiers,
receipts, assets, and links. The migration history already uses fixed schema
snapshots rather than mutable ORM metadata (`0001_m0_schema.py`,
`0007_selective_ocr.py`, `0009_case_compounds.py`); keep that discipline.

High-risk areas:

- `documents.asset_sha256`, `documents.capture_id`, `pages.document_id`, and
  `passages.page_id` anchor existing citations, derived-artifact receipts, and
  search. Do not rename, repurpose, or delete them to force an Artifact model.
  Introduce an Artifact/ArtifactVersion layer and backfill PDF Asset/Document/
  Page relationships with stable compatibility views or adapters.
- `processing_runs.document_id/page_id` is a valuable immutable receipt ledger
  but cannot target a web capture, API response, image region, dataset row, or
  tool invocation. Add a new typed subject/reference relation before widening
  the legacy table; do not erase OCR lineage.
- Findings exist in two synchronized places: canonical Markdown file and
  `findings` DB cache. `FindingRecheckProposal` compares file hash and DB
  timestamp before applying changes. Any richer Claim/Finding model must keep
  atomic file/DB semantics and avoid treating a cache update as a narrative
  rewrite.
- `CorkboardCard` has a database check requiring exactly one Page or Entity;
  edges and their evidence refs have precise versioned history. Add card target
  types or a target-reference table additively. Do not make an existing cited
  Page card point at a newly invented generic node without preserving its
  page-level identity and current proof history.
- Entity uniqueness (`case_id`, normalized name, type), global alias uniqueness,
  and one-concept-per-entity membership intentionally fail closed. Future
  candidate-resolution tables should be separate from accepted memberships;
  weakening uniqueness before review provenance exists risks silent merges.
- Jobs, feeds, watches, ThreadWatchRun uniqueness, and collection-proposal
  fingerprints encode idempotency and live historical receipts. Add new task
  and capability-run tables; do not overload `jobs.payload` into the sole
  canonical research plan or mutate past results.
- M1 Thread state is work-state, not a mirror of Jobs, Thread Pulls, Thread
  Watches, Watch Runs, feeds, or Scout history. Keep the eight M1 tables
  additive and their Current Read/state/Resolution histories append-oriented;
  do not bulk-convert legacy records into v2 semantics.
- `Resolution.accepted_by` is attribution only. Do not promote it, or the
  absence of an MCP acceptance tool, into an authorization claim before
  authenticated Authority Decisions have an explicit design and audit trail.
- Scout proposal materialization is explicitly atomic and approval-gated.
  Generalizing it must retain the distinction between discovery metadata,
  accepted collection scope, and acquired evidence.

What should **not** be rewritten merely for architectural cleanliness:

- the SHA-256 raw-object layout, atomic file publication, and read-only
  originals;
- Capture/Asset provenance, Page/Passage citation anchors, and selective OCR
  receipt verification;
- Findings Markdown as canonical narrative and the DB cache pattern;
- PostgreSQL FTS/trigram and the leased-job implementation before real scale
  evidence demonstrates a limit;
- Corkboard's hypothesis/inferred/evidenced/snipped constraints and its
  versioned evidence-review ledger;
- the focused one-image/two-role Compose deployment.

## Existing PRD reconciliation

### Still strongly aligned

The final PRD's Case organizing unit; Docarr/Papermill/Stacks/Librarian/
Lightbox/Corkboard/Findings vocabulary; PostgreSQL-first architecture;
immutable Asset and Capture lineage; lexical-before-vector search; page-level
citation; Findings Markdown; untrusted-source material; coverage-aware
absence; hypotheses that remain visibly cheap; human-reviewed consequential
changes; and boring deployment are all validated by the implementation and
remain aligned with `docs/PRODUCT_CONSTITUTION.md`.

The M0 through M4 ideas that became implementation are visible in migrations
`0001`–`0011`, cases, test fixtures, and the modules above: exact evidence
chain, Corkboard review, overnight feed/job spine, selective OCR, Thread Watch
and Case compounding, approval-gated Scout, and the additive M1 investigation
spine.

### Superseded by the Constitution and Vision

`sourcery-final-prd.md` defines a primary-source, PDF/corpus-centered engine
with a relatively narrow agent interface. The new Vision explicitly widens
evidence to web captures, APIs, datasets, media, tool results, and manually
recorded observations; it calls for external capabilities, autonomous
investigation, investigation memory, and a richer experience. The PRD's
implicit assumption that rigorous research can remain primarily an agent norm
instead of stored research concepts is no longer sufficient.

The PRD's milestone ordering and named technology candidates (for example,
Docling, OCRmyPDF, Whisper, pgvector, PDF.js, graph-canvas library, Ollama)
are historical choices/open options, not present contracts. The current code
uses pypdf/PyMuPDF/Tesseract/browser-native PDF rendering and has no model
dependency. Do not infer an obligation to adopt a listed PRD library.

### Decisions to reopen

- Whether `Case` remains the only top-level organizer, or becomes one kind of
  investigation above persistent questions/tasks/runs.
- Whether Findings alone are canonical narrative outputs, and how Claims,
  Observations, Leads, and hypotheses relate without duplicating conclusions.
- The generalized Artifact/Capture/ProcessingRun shape and minimum evidence
  receipt requirements for external tool results.
- The appropriate authorization/safety/retention model for public research,
  sensitive material, collection scope, cost, and publication.
- The boundary between current Librarian evidence retrieval and future
  autonomous/research-capability orchestration.
- Whether and when more workers, GPU work, semantic retrieval, or an external
  search projection are justified by observed user need.

### Valuable terminology to retain

Retain **Sourcery**, **Case**, **Source**, **Capture**, **Asset**,
**ProcessingRun**, **Librarian**, **Lightbox**, **Corkboard**, **Finding**,
**Thread Pull**, **Thread Watch**, **red string**, **proof drawer**, and
**Case Pulse**. They are already expressed in code and make the evidence-first
model legible. Treat **Docarr**, **Papermill**, and **Stacks** as useful
product-language umbrellas, not compulsory service boundaries.

## Recommended next architectural questions

Before major v2 changes begin, answer these questions rather than committing to
a broad implementation sequence:

1. What is the minimum generalized EvidenceArtifact/Capture/Version model that
   can represent PDFs, web snapshots, API responses, media, data rows, and
   manual observations while preserving current Page citations exactly?
2. Which concepts must be first-class and durable—Observation, Claim, Lead,
   ResearchQuestion, ResearchTask, ResearchRun, Contradiction—and which remain
   views or affordances to avoid ceremony?
3. What exact provenance receipt is required for an external API, OSINT tool,
   browser capture, model call, or MCP invocation, including request scope,
   response artifact, tool/version, policy decision, and cost?
4. Where are the safety boundaries for autonomous collection, sensitive people
   and data, collection widening, credentials, paid services, external
   publication, and human review—and how are those decisions persisted?
5. How should research memory record searches tried, sources excluded, failed
   leads, rejected identity links, contradictions, and corrections without
   turning every exploratory action into a burdensome workflow?
6. What should a user see first when opening an investigation so the four
   Constitution questions are answered before they encounter implementation
   machinery or a graph?
7. How will Corkboard cards, evidence refs, and review semantics extend to
   artifacts and claims without weakening the current cheap-hypothesis /
   expensive-certainty distinction?
8. What interface separates generalized capabilities/connectors from a
   research planner, and what bounded delegation contract stops autonomous work
   before cost, scope, privacy, or publication consequences escalate?
9. What worker protocol is needed before distributed CPU/GPU machines are
   introduced: capability discovery, priority, leases/heartbeats, artifact
   transfer, cancellation, retry, and polite resource arbitration?
10. Which representative non-PDF investigations should be accepted as design
   fixtures so the generalized model is proven against real evidence rather
   than only clean PDF abstractions?

## Bottom line

**Build on this and substantially refactor it—do not start over.**

`src/sourcery/intake.py`, `repository.py`, `ocr_artifacts.py`,
`findings.py`, `jobs.py`, `corkboard.py`, `investigations.py`, and migrations
`0001`–`0011` contain the difficult, test-backed evidence, provenance, and M1
work-history behaviors a reboot should inherit. Starting over would discard
precise page citation, immutable originals, processing receipts, durable job
recovery, canonical Findings, evidence-reviewed hypotheses, and the new
additive Case/Thread spine merely to obtain cleaner names.

The refactor should be evolutionary: introduce generalized investigation and
artifact concepts alongside these proven PDF/case projections, then move new
capabilities onto the new abstractions as their provenance and safety contracts
are settled. The new Vision is broader than the current system, not evidence
that its existing integrity kernel is wrong.
