# Sourcery v2 F0 Foundation Documentation Bundle

This bundle contains the final foundation-design pass for branch
`reboot/investigative-system`. It changes Markdown documentation only. It does
not implement Sourcery or modify application code, migrations, tests, or
deployment files.

## Verdict

**F0 READY WITH MINOR CLEANUP**

The remaining cleanup is to commit these reconciled documents and then begin a
fresh roadmap and implementation-planning task.

## Files replaced

- `docs/VISION.md`
- `docs/INVESTIGATION_DOMAIN_MODEL.md`
- `docs/UX_AND_INFORMATION_ARCHITECTURE.md`
- `docs/RESEARCH_MEMORY.md`
- `docs/AUTONOMOUS_RESEARCH_ARCHITECTURE.md`
- `docs/REFERENCE_INVESTIGATIONS.md`
- `docs/DOCUMENTATION_MAP.md`

## Files added

- `docs/EVIDENCE_AND_PROVENANCE.md`
- `docs/CLAIMS_CONFIDENCE_AND_CONTRADICTION.md`
- `docs/FOUNDATION_F0_REVIEW.md`

## Apply

From the Sourcery repository root:

```bash
git checkout reboot/investigative-system
git status --short
```

Extract the ZIP into the repository root so its `docs/` directory overlays the
repository's `docs/` directory. Then inspect and commit:

```bash
git diff -- docs/
git add docs/
git commit -m "Finalize Sourcery v2 F0 foundation"
```

Do not use `git add -A` unless unrelated working-tree changes have already been
reviewed.

## Next phase

The next task should create `docs/ROADMAP.md`, derive v2 vertical milestones
from the reference investigations, identify the first additive schema/API
slice, define compatibility and migration invariants, and propose only the ADRs
required before that slice. It should stop before implementation.
