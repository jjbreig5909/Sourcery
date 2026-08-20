# ADR-0002: Structured Finding Lineage Beside Canonical Markdown

**Status:** Accepted

**Date:** 2026-08-20

## Context

Existing Findings are durable Markdown files under the configured Findings root. `FindingService` validates Case-owned Page citations, enriches their provenance, atomically replaces the destination file, and then writes the `findings` PostgreSQL cache/projection. Accepted Finding rechecks use a file-content hash plus the cached `updated_at` value to reject stale proposals and restore the original file if the database transaction fails.

Foundation F0 requires a Finding to show which Threads and optional Resolutions contributed to it. M1 does not yet have generalized Claims, Claim revisions, Anchors, Evidence Relationships, or Finding-version records, and it must not weaken the proven file/cache behavior to imitate them.

## Decision

1. Existing Finding Markdown remains the canonical human-readable narrative. M1 does not split that narrative into relational fragments or rewrite it to embed Thread lineage.
2. The current `findings` table remains the searchable database cache/projection of that Markdown and retains its existing fields and compatibility status vocabulary.
3. M1 adds PostgreSQL `finding_contributions` as a structured sidecar. An active contribution links one existing Finding to one same-Case Thread and, optionally, to a Resolution belonging to that Thread. It records a concise contribution note, display order, creator attribution, and creation time.
4. Contribution withdrawal is one-way and recorded on the sidecar row with actor, reason, and time. Withdrawal does not edit the Finding file or erase the original lineage assertion. Brief and default lineage reads use active contributions; the full lineage read includes withdrawn history.
5. A legacy Finding with zero contribution rows is valid. M1 does not infer lineage from Markdown, citations, Case research questions, Corkboard edges, Pulls, Watches, shared Page IDs, or title similarity.
6. Finding creation remains a file-and-cache operation owned by `FindingService`. Contribution creation is a separate operation owned by the M1 investigation service after the Finding exists. Failure to add lineage cannot roll back, rewrite, or orphan an otherwise valid Finding creation.
7. Existing Page citations, citation ownership validation, Markdown rendering, atomic replacement, permissions, cache insertion, file/hash stale checks, recheck proposals, recheck decisions, and rollback-on-failed-acceptance behavior remain unchanged.
8. M1 lineage says only that a Thread or Resolution contributed to a Finding. It does not assert support, contradiction, authority, confidence, or proof. Future Claim and Evidence Relationship lineage may be added beside these links without reinterpreting them.

## Alternatives Considered

- Make SQL the canonical Finding narrative. Rejected because it would discard the portable, reviewable, human-readable Finding contract and complicate current file/cache atomicity.
- Store lineage only in Markdown front matter. Rejected because cross-Thread queries and integrity checks would depend on parsing and rewriting canonical files.
- Infer contribution rows from existing citations, questions, or Corkboard history. Rejected because shared evidence does not establish investigative contribution and the migration would fabricate authorship and lineage.
- Rewrite all legacy Finding files during migration. Rejected because it creates risk without adding trustworthy information.
- Couple contribution insertion to `FindingService.create_finding`. Rejected because sidecar validation failure would widen the current cross-store transaction boundary and threaten proven creation semantics.
- Wait for generalized Claims and Anchors. Rejected because explicit Thread/Resolution lineage is useful and trustworthy now when kept narrow.

## Consequences

- Existing and new Findings remain readable and searchable exactly as before, including when no M1 spine exists.
- M1 can query Finding-to-Thread and Finding-to-Resolution lineage without parsing Markdown.
- The file narrative and structured lineage have different authorities by design: the file is authoritative for Finding prose; PostgreSQL is authoritative for contribution links.
- A Finding content change does not automatically change or delete its contribution links. Later Claim/Finding revision design must decide when dependent lineage requires recheck.
- M1 cannot yet express material Claim-level contribution or exact Evidence Relationship roles; it must not use the sidecar note as a substitute.

## Compatibility Impact

- The `findings` table, Finding IDs, file paths, Markdown bytes, citations, statuses, and recheck ledgers are untouched by the migration.
- The new sidecar permits zero rows for every pre-M1 Finding.
- Existing `create_finding`, `propose_finding_recheck`, `get_finding_recheck`, and browser decision contracts remain available and unchanged.
- New lineage HTTP/MCP operations are additive and never edit canonical Markdown.
