# Sourcery

Sources plus sorcery: a private, agent-first primary-source knowledge engine.

The product contract is [`sourcery-final-prd.md`](sourcery-final-prd.md). This folder is the M0 implementation: one trustworthy chain from an approved public PDF URL to an immutable Asset, page-addressable text, PostgreSQL full-text search, Librarian MCP tools, an exact-page Lightbox, and a structured Markdown Finding. The post-gate stretch also proves one skeletal Corkboard with a Page, Entity, hypothesis edge, and bounded Pull receipt.

## M0 topology

```text
agent --stdio MCP--> Librarian --------> Corkboard receipts
                         |
browser -----------> FastAPI / Lightbox
                         |
manual intake --> Docarr + Papermill --> PostgreSQL 16
                         |                    |
                    immutable PDFs       page FTS + metadata
                         |
                    Findings Markdown (canonical; database is a search cache)
```

There are two services: `sourcery` and an isolated `postgres`. Manual ingestion runs as a short-lived command in the application image. There is no Redis, queue broker, vector database, separate search service, OCR service, or model dependency in M0.

## Data boundaries

| Data | Container path | Local default | Live intent |
|---|---|---|---|
| PostgreSQL and indexes | `/var/lib/postgresql/data` | named volume `sourcery-postgres` | `/mnt/cache/sourcery-hot/postgres` |
| Immutable originals | `/data/raw` | `./var/raw` | `/mnt/disk9/sourcery/raw` |
| Canonical Findings | `/data/findings` | `./findings` | `/mnt/disk9/sourcery/findings` plus Git |

Assets use `sha256/aa/bb/<digest>.pdf`, are published atomically, and are mode `0444`. Captures retain the acquisition URL, referrer, timestamp, selected HTTP metadata, collector version, status, and error. Findings are mode `0644` Markdown with YAML front matter and are written atomically.

## Local start

```bash
cd /Users/jeff/Development/Jefflix/Sourcery
cp .env.example .env
# Replace SOURCERY_POSTGRES_PASSWORD in .env with a local random value.
docker compose build
docker compose up -d postgres
docker compose run --rm sourcery alembic upgrade head
docker compose up -d sourcery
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

- `list_cases`, `create_case`, `get_case_coverage`, and `corpus_stats`
- `search`, `search_exact`, `get_document`, `get_page`, and `get_passage_context`
- `inspect_provenance` and citation-validated `create_finding`
- `create_entity`, `create_corkboard`, `pin_to_corkboard`, and `connect_cards`
- bounded `pull_thread` and `get_corkboard`

All source text responses say `content_is_untrusted_evidence: true`, instruct the agent not to follow source-material instructions, and cap results at 50. Absence language includes current searchable coverage.

Run the real-transport smoke test:

```bash
docker compose run --rm sourcery python scripts/mcp-smoke.py
SOURCERY_CORKBOARD_ID=BOARD_ID \
  docker compose run --rm sourcery python scripts/mcp-smoke.py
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

The suite covers Case persistence, immutable intake and deduplication, rejected-file capture history, page extraction, PostgreSQL FTS/exact search, coverage, Librarian evidence labeling/caps, Lightbox asset authorization, atomic/citation-validated Findings, typed Corkboard validation, bounded Pull receipts, and the visual board.

## Live Jefflix deployment

The LAN-only M0 service is live at `http://192.168.0.136:8777` through the Compose Manager project `/boot/config/plugins/compose.manager/projects/Sourcery`.

| State | Live path |
|---|---|
| Project source | `/mnt/cache/sourcery-hot/project` |
| PostgreSQL | `/mnt/cache/sourcery-hot/postgres` |
| Immutable Assets | `/mnt/disk9/sourcery/raw` |
| Canonical Findings | `/mnt/disk9/sourcery/findings` |
| Verified backups | `/mnt/disk9/sourcery/backups` |

The box-only `.env` is mode 600. PostgreSQL has no published port, and Sourcery is absent from the public proxy/tunnel. See the runbook for the placement correction and recoverable cache staging snapshot.

The first live Corkboard is [`First red string`](http://192.168.0.136:8777/corkboard/board_27cbe109-16d2-466e-83b4-3807e6037d2f). It pins July 2021 page 7 to the concept `Transitory inflation framing`, labels its only edge `hypothesis`, and preserves one three-query Pull-the-Thread receipt.

## Current limitations

- M0 only accepts approved PDF URLs through the manifest/CLI path.
- Pages without embedded text remain visible as `empty_needs_ocr`; OCR is intentionally deferred.
- One page-sized Passage is used for each searchable page.
- Lightbox relies on the browser's native PDF renderer.
- Findings can be created but not updated through MCP yet.
- Corkboard is a read-only visual receipt: there is no drag/drop, entity extraction, aliasing, approval workflow, or edge promotion.
- Pull the Thread records bounded PostgreSQL searches only; it does not crawl, call a model, synthesize an answer, or change hypothesis status.
- Jobs, scheduled backups, and automated integrity sweeps remain later work.

See [`docs/sourcery.md`](../docs/sourcery.md) for the live-state boundary and [`runbooks/05-sourcery-first-spell.md`](../runbooks/05-sourcery-first-spell.md) for acceptance/deployment status.
