# Sourcery

Sources plus sorcery: a private, agent-first primary-source knowledge engine.

The product contract is [`sourcery-final-prd.md`](sourcery-final-prd.md). This folder contains the proven M0/M1 evidence chain, M2A overnight spine, M2B selective OCR, M3 Case-compounding Thread Watch, and M4 approval-gated Scout (all live through August 7, 2026). Approved feeds, page-level OCR, document-scoped rechecks, and metadata-only scouting use PostgreSQL-leased work in the same resource-bounded worker; immutable intake, search, Lightbox, Findings, Corkboard, and human review retain their existing contracts.

## Current topology

```text
agent --stdio MCP--> Librarian --------> Corkboard receipts
                         |
browser -----------> FastAPI / Lightbox
                         |
manual intake --> Docarr + Papermill --> PostgreSQL 16
approved feed --> leased worker --------> jobs + page FTS
scan page -----> CPU Tesseract ---------> derived OCR receipt
                         |
                    immutable PDFs
                         |
                    Findings Markdown (canonical; database is a search cache)
```

There are two application process types from one image: `sourcery` serves FastAPI/MCP and `worker` runs Docarr/Papermill/OCR, Thread Watch, and Scout jobs. An isolated `postgres` is both system of record and durable job queue. Tesseract runs CPU-only in the worker, one page at a time; there is no Redis, Celery, Kafka, vector database, separate search/OCR/Scout service, or model dependency in the worker.

## Data boundaries

| Data | Container path | Local default | Live intent |
|---|---|---|---|
| PostgreSQL and indexes | `/var/lib/postgresql/data` | named volume `sourcery-postgres` | `/mnt/cache/sourcery-hot/postgres` |
| Immutable originals | `/data/raw` | `./var/raw` | `/mnt/disk9/sourcery/raw` |
| Durable derived OCR | `/data/derived` | `./var/derived` | `/mnt/disk9/sourcery/derived` |
| Canonical Findings | `/data/findings` | `./findings` | `/mnt/disk9/sourcery/findings` plus Git |

Assets use `sha256/aa/bb/<digest>.pdf`, are published atomically, and are mode `0444`. Captures retain the acquisition URL, referrer, timestamp, selected HTTP metadata, collector version, status, and error. Findings are mode `0644` Markdown with YAML front matter and are written atomically.

Derived OCR is durable working state but remains rebuildable from an immutable Asset plus the recorded processing profile. The web and worker mount the same `/data/derived`; matching `text.txt`, `words.tsv`, and `receipt.json` bytes are reused, while a hash conflict fails closed. Derived files never replace or extend the provenance chain of the original PDF.

## Local start

```bash
cd /Users/jeff/Development/Jefflix/Sourcery
cp .env.example .env
# Replace SOURCERY_POSTGRES_PASSWORD in .env with a local random value.
mkdir -p var/raw var/derived findings
docker compose build
docker compose up -d postgres
docker compose run --rm sourcery alembic upgrade head
docker compose up -d sourcery worker
curl -fsS http://localhost:8777/healthz
```

PostgreSQL has no published host port. Lightbox listens on `http://localhost:8777` by default.

## Reproduce the First Spell

The explicit seed is [`cases/fed-monetary-policy-2016-2026/seed.json`](cases/fed-monetary-policy-2016-2026/seed.json). It contains the 20 approved PDFs from the Federal Reserve's official Monetary Policy Report index; it does not discover or crawl additional URLs.

```bash
docker compose run --rm sourcery \
  python -m sourcery.cli ingest-manifest \
  cases/fed-monetary-policy-2016-2026/seed.json

docker compose run --rm sourcery \
  python -m sourcery.cli search CASE_ID "transitory bottlenecks" --limit 5

docker compose run --rm sourcery \
  python -m sourcery.cli coverage CASE_ID
```

The ingestion command is idempotent by successful capture URL. It reuses processed Documents and reprocesses acquired-but-unprocessed ones.

## Selective OCR operation

Native extraction classifies every PDF Page into one of seven states:

| State | Ordinary search behavior |
|---|---|
| `unclassified` | excluded until deliberate reclassification |
| `native_searchable` | searches normalized native PDF text |
| `ocr_searchable` | searches accepted Tesseract text |
| `ocr_pending` | excluded while a durable page job is queued or leased |
| `ocr_quarantined` | retained for inspection but excluded from normal search |
| `ocr_failed` | excluded and surfaced in coverage/Pulse |
| `blank` | intentionally excluded; not treated as a failure |

Reclassifying reads immutable originals and preserves Page IDs, citations, OCR history, and existing accepted OCR. Preview the status transition before scheduling work:

```bash
docker compose run --rm sourcery \
  python -m sourcery.cli reclassify-case CASE_ID

docker compose run --rm sourcery \
  python -m sourcery.cli reclassify-case CASE_ID --enqueue-ocr
```

To request controlled reprocessing of one Page, supply a short reason. The normal request reuses an equivalent current-profile job; `--force` creates a new high-priority receipt without deleting prior runs or artifacts:

```bash
docker compose run --rm sourcery \
  python -m sourcery.cli request-reprocessing PAGE_ID \
  --reason "Recheck the exact-page citation"

docker compose run --rm sourcery \
  python -m sourcery.cli request-reprocessing PAGE_ID \
  --reason "Repeat with the current profile" --force
```

### NARA exact-page gate

[`cases/nara-iscap-2014-030/seed.json`](cases/nara-iscap-2014-030/seed.json) contains one approved seven-page NARA scan and no discovery rule. Ingest it normally, keep the worker running until Case Pulse reports no queued, leased, retrying, or failed OCR jobs, search for `P4Y aircraft frontier`, open Page 1 in Lightbox, and create a structured Finding through `create-finding` or Librarian.

The verifier accepts four arguments or a JSON object with `case_id`, `document_id`, `page_id`, and `finding_path`. The Finding path is relative to `/data/findings`; raw, derived, and Findings roots come from the same application settings used by the worker. It reads a verifier-specific bounded seven-Page Document projection, explicitly retrieves Page 1 plus any actual quarantined Pages, parses one bounded structured Finding, runs bounded searches, checks aggregate coverage/Pulse, and streams the immutable Asset plus selected `text.txt` and `words.tsv`. Canonical `receipt.json`, decoded retained text, OCR profile/engine/version/status/warnings/confidence/metrics, selected ProcessingRun, searchable Page, and deterministic 1,200-character search projection must agree. The Finding coverage statement must carry the reconciled counts and document-scoped absence qualification specified in Runbook 05. Actual quarantined Page text is probed through exact and ordinary search; a Case with none reports zero checked Pages. Stdout is exactly one sanitized JSON receipt, including for ordinary service failures.

```bash
docker compose run --rm sourcery \
  python -m sourcery.cli ingest-manifest \
  cases/nara-iscap-2014-030/seed.json

docker compose run --rm sourcery \
  python -m sourcery.cli pulse CASE_ID

docker compose run --rm sourcery \
  python scripts/verify-selective-ocr.py \
  CASE_ID DOCUMENT_ID PAGE_ID cases/CASE_SLUG/findings/FINDING_ID.md
```

## Run the approved overnight feed

The checked-in [`cases/federal-register-2025/seed.json`](cases/federal-register-2025/seed.json) approves only the Office of the Federal Register API and canonical GovInfo PDFs. It bounds discovery to the first 1,000 documents published from January 1 through January 15, 2025.

```bash
docker compose run --rm sourcery \
  python -m sourcery.cli configure-feed \
  cases/federal-register-2025/seed.json

docker compose up -d worker

docker compose run --rm sourcery \
  python -m sourcery.cli pulse CASE_ID

curl -fsS http://localhost:8777/api/cases/CASE_ID/pulse
```

The scheduler creates one idempotent poll job per due feed slot. The poll job creates one idempotent `ingest_pdf` job per Federal Register document number. A claim lasts five minutes by default; if the worker disappears, PostgreSQL makes the same job claimable after expiry. Handler failures retry with bounded exponential backoff and become terminal after the configured attempt limit. Completed jobs remain as receipts.

Case Pulse reports feed timing, queued/leased/succeeded/failed jobs, expired leases, retries, processing coverage, and bounded recent errors. It never returns job payloads or source text. Librarian exposes the same snapshot through `get_case_pulse`.

## Give an agent Librarian access

Keep the Compose application running, then register the stdio server once:

```bash
codex mcp add sourcery -- \
  docker compose \
  --project-directory /Users/jeff/Development/Jefflix/Sourcery \
  -f /Users/jeff/Development/Jefflix/Sourcery/docker-compose.yml \
  exec -T sourcery python -m sourcery.mcp_server
```

Librarian exposes:

- `list_cases`, `create_case`, `get_case_coverage`, `get_case_pulse`, and `corpus_stats`
- `search`, `search_exact`, `get_document`, `get_page`, and `get_passage_context`
- `inspect_provenance` and citation-validated `create_finding`
- `create_entity`, `create_corkboard`, `pin_to_corkboard`, and `connect_cards`
- bounded `pull_thread` and `get_corkboard`

All source text responses say `content_is_untrusted_evidence: true`, instruct the agent not to follow source-material instructions, and cap results at 50. Absence language includes current searchable coverage.

Run the real-transport smoke test:

```bash
docker compose run --rm sourcery python scripts/mcp-smoke.py
docker compose run --rm -e SOURCERY_CORKBOARD_ID=BOARD_ID \
  sourcery python scripts/mcp-smoke.py
SOURCERY_BASE_URL=http://sourcery:8777 \
  docker compose run --rm sourcery python scripts/verify-first-spell.py
```

## Tests

Tests create and reset `sourcery_test`; they refuse a database name without the `_test` suffix. They do not touch the development corpus.

```bash
docker compose run --rm sourcery pytest -q
docker compose run --rm sourcery alembic check
docker compose config --quiet
```

The suite covers the original evidence chain plus approved feed validation, cursor-bounded Federal Register discovery, PostgreSQL lease recovery/retries, idempotent worker dispatch, selective OCR classification/artifacts/search, complete source-title preservation, Case-scoped integrity verification, honest Case Pulse aggregates, and MCP/HTTP/CLI exposure.

## Live Jefflix deployment

The LAN-only Sourcery service is live at `http://192.168.0.136:8777` through the Compose Manager project `/boot/config/plugins/compose.manager/projects/Sourcery`. M2B selective OCR plus the M3 Thread Watch and M4 Scout gates were proven on August 7, 2026; Runbook 05 holds the dated deployment, review, exact-page, and restore receipts.

| State | Live path |
|---|---|
| Project source | `/mnt/cache/sourcery-hot/project` |
| PostgreSQL | `/mnt/cache/sourcery-hot/postgres` |
| Immutable Assets | `/mnt/disk9/sourcery/raw` |
| Durable derived OCR | `/mnt/disk9/sourcery/derived` |
| Canonical Findings | `/mnt/disk9/sourcery/findings` |
| Verified backups | `/mnt/disk9/sourcery/backups` |

The box-only `.env` is mode 600 and sets `SOURCERY_DERIVED_PATH=/mnt/disk9/sourcery/derived`. PostgreSQL has no published port, the worker has no published port, and Sourcery is absent from the public proxy/tunnel. See the runbook for the proven storage preflight, placement correction, protected recoverable cache staging snapshot, and dated M2B proof receipts.

The first live Corkboard is [`First red string`](http://192.168.0.136:8777/corkboard/board_27cbe109-16d2-466e-83b4-3807e6037d2f). It remains the original read-only acceptance receipt. The interactive acceptance surface is [`Interactive acceptance`](http://192.168.0.136:8777/corkboard/board_76df091c-5d8e-40cb-bdb6-6be1c5d96ddc).

## Use the interactive Corkboard

1. Open an exact Page in Lightbox, such as [July 2021 page 7](http://192.168.0.136:8777/lightbox/pages/page_49c68e8d-7b74-4036-918b-4417a4da4ee0?q=bottlenecks).
2. In `Pin to Corkboard`, choose a board and pin the exact Page. Repeating the action is idempotent.
3. On the board, drag a card or focus it and use an arrow key; hold Shift to move five coordinate points. Positions persist on release/keyup.
4. Choose `Connect cards`, select two cards, and state the relationship. Browser-created edges are always red-string `hypothesis` records.
5. In the matching Proof drawer entry, enter one research question and one to five newline-separated searches, then `Pull the Thread`.
6. Open any returned Page link to verify its original PDF, hash, acquisition receipt, and extraction record in Lightbox.

The live acceptance board records Page card `card_5b5c117b-eb62-43f3-82bb-1fa3344caa42`, Entity card `card_4a61eda6-c79d-4753-83e2-2bfd7dea0d19`, hypothesis `edge_cef234b9-1b68-4139-b709-c2d2849b334e`, and ten-Page Pull receipt `pull_53d689ab-1e3d-4e0a-b62c-a3db8ea1f42b`. The Finding count remained unchanged during the interaction.

## Review cited edge revisions

Agents can use `propose_edge_revision` to record a versioned proposal with exact Case-owned Page excerpts, then `get_edge_review` to inspect its status and citations. Proposals never change an edge. In the browser Proof drawer, Jeff can accept, edit-and-accept, or reject a pending proposal; competing proposals become stale after an acceptance. `lookup_entities` searches only curated Case Entities, not corpus-wide mentions.

The live acceptance edge is now version 2 `evidenced/solid`. Proposal `proposal_9bb4de54-17c6-4c85-a873-db2cdb92c398` was rejected by decision `decision_15133a03-4a88-4531-8aa4-a72776682800`; cited proposal `proposal_808cbbf0-0d45-4c55-aac8-b3a06de6ec9e` was edit-and-accepted by decision `decision_15900816-4ad5-4cb4-9d24-77fcb4573569`. Its current proof opens [July 2021 page 7](http://192.168.0.136:8777/lightbox/pages/page_49c68e8d-7b74-4036-918b-4417a4da4ee0) and limiting [March 2024 page 12](http://192.168.0.136:8777/lightbox/pages/page_c7ec2c81-4d97-4a46-b6e1-7c3f174edceb). Reviewer labels are attribution metadata, not authentication. The Finding count remains one.

## Current limitations

- Manual PDF intake still accepts only approved URLs through the manifest/CLI path.
- One page-sized Passage is used for each searchable page.
- Lightbox relies on the browser's native PDF renderer.
- Findings can be created but not updated through MCP yet.
- Corkboard interaction is intentionally narrow: there is no entity extraction, aliasing, card deletion, note editing, edge deletion, authenticated reviewers, or evidence editing on an existing proposal.
- New boards and Entities still come from Librarian/agent tools; the browser pins Pages to existing boards and manipulates existing cards.
- Pull the Thread records bounded PostgreSQL searches only; it does not crawl, call a model, synthesize an answer, or change hypothesis status.
- M2A polls one Federal Register connector and processes one job at a time; additional connectors and multi-worker lease heartbeats remain later work.
- Selective printed-text OCR is CPU-only; handwriting, difficult vision-language extraction, table reconstruction, confidence-based quarantine promotion, GPU leasing, and transcription remain later work.
- Backup/restore is proven manually; scheduled backups and automated integrity sweeps remain later work.

When this tree is embedded in the parent Jefflix operations checkout, the live-state boundary and deployment record live at `docs/sourcery.md` and `runbooks/05-sourcery-first-spell.md` in that parent repository.
