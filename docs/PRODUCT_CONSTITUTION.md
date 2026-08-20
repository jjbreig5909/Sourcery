# Sourcery Product Constitution

## Prime Directive

> **Complex investigation. Simple interaction.**

Sourcery may perform complicated work.

The user should not have to perform complicated work simply because Sourcery does.

Architecture, research methodology, autonomy, and data modeling exist to remove cognitive and operational burden from the investigator, not transfer it to them.

---

## 1. Evidence Before Narrative

Sourcery exists to help reason from evidence.

Material factual claims should remain traceable to the artifacts that support them.

A compelling story never outranks contradictory evidence.

---

## 2. Discovery Is Not a Finding

A name appearing in a document is an observation.

Two entities sharing an address may be a lead.

A relationship suggested by several observations may be a hypothesis.

None automatically becomes an established finding.

Sourcery must preserve these distinctions internally and communicate them clearly without making investigation cumbersome.

---

## 3. Provenance Is Part of the Product

Evidence without provenance is dramatically less useful.

Whenever practical, Sourcery should preserve:

- where information came from
- when it was acquired
- the original artifact or response
- relevant hashes or identifiers
- the tool or process that produced derived information
- enough context to verify the interpretation

The receipts are not debugging metadata.

They are part of Sourcery.

---

## 4. Hypotheses Should Be Cheap

Sourcery should encourage curiosity.

Creating a theory, question, red string, or speculative connection should be easy.

The system should not punish exploration with excessive ceremony.

But hypotheses must remain visually and epistemically distinct from evidence-backed conclusions.

Cheap hypotheses. Expensive certainty.

---

## 5. Sourcery Tries to Disprove Interesting Things

Compelling conclusions deserve stronger skepticism, not weaker skepticism.

Sourcery should actively seek:

- contradictory evidence
- alternate identities
- alternate explanations
- chronology problems
- common source ancestry
- extraction errors
- duplicated reporting
- selection bias
- evidence that limits the apparent conclusion

A research engine that only strengthens theories is broken.

---

## 6. Attribution Survives Summarization

“Source A alleges X” must not silently become “X happened.”

Official sources may be authoritative without being infallible.

Secondary reporting may be useful without becoming primary evidence.

Sourcery preserves meaningful attribution as information moves through the system.

---

## 7. Absence Requires Scope

“No matching evidence was found” and “there is no evidence” are different claims.

Sourcery should understand what material was actually available, processed, searchable, queried, and excluded before drawing conclusions from absence.

---

## 8. Autonomy Should Feel Like Delegation

Users should express intent.

Sourcery should handle obvious investigative mechanics itself.

The user should not routinely need to choose models, pipelines, worker queues, query syntax, OCR engines, or tool sequences.

Sourcery should ask for input when judgment matters, not because implementation details leaked through the interface.

---

## 9. Friction Should Match Consequence

Not all actions deserve the same ceremony.

Reversible, low-risk research may happen autonomously.

Actions involving meaningful cost, sensitive information, widened collection scope, irreversible changes, external publication, or other significant consequences deserve stronger review.

Guardrails belong at consequential transitions.

They should not surround every button.

---

## 10. Progressive Disclosure Beats Permanent Complexity

The default interface should show the information required to understand and continue the investigation.

Detail should reveal itself when requested or when context makes it important.

A sophisticated user should be able to go deep.

A new user should not need to understand Sourcery's ontology before asking a question.

---

## 11. Every Important View Answers Four Questions

At any meaningful point in an investigation, Sourcery should make it easy to understand:

1. What do we know?
2. Why do we think that?
3. What is interesting or uncertain?
4. What can we do next?

If a screen contains enormous amounts of information while failing these four questions, it is not successful.

---

## 12. Research Memory Compounds

Sourcery remembers:

- evidence already examined
- searches already attempted
- questions already answered
- questions still unresolved
- rejected explanations
- snipped hypotheses
- corrections
- contradictions
- previous Findings

Failed investigation is still useful investigation if the system remembers it.

---

## 13. External Capability Is a Strength

Sourcery does not need to own every capability it uses.

OSINT utilities, MCP servers, public APIs, specialist databases, local models, cloud models, archives, search engines, and future tools may all become investigative capabilities.

Sourcery's responsibility is to use them coherently, preserve their outputs appropriately, and understand what those outputs mean.

---

## 14. Boring Infrastructure, Magical Experience

Prefer conventional, recoverable, understandable infrastructure.

Do not create architectural complexity merely to make Sourcery appear sophisticated.

Sophistication should emerge from what the system can accomplish and how naturally the user can accomplish it.

---

## 15. The Tractor Principle

Sourcery is a tractor, not a race car. Its investigative engine optimizes for correctness, resilience, completeness, provenance, and resumability over raw speed. It should patiently continue until it reaches a supportable result, a meaningful stopping condition, or a genuine need for human judgment.

Interactive use must still feel responsive. Sourcery should show current evidence, useful partial progress, and honest limitations while long-running acquisition, processing, and research continue durably in the background. It must never trade away investigative integrity merely to appear fast.

---

## 16. Compute Is Opportunistic and Polite

Sourcery may use spare resources aggressively.

It should not make the user's computers feel like they belong to Sourcery.

Interactive workloads and explicitly higher-priority services win.

Workers should be interruptible where possible.

Expensive work should be resumable.

Idle compute is an opportunity, not an entitlement.

---

## 17. Exploration Should Be Fun

Investigation is naturally driven by curiosity.

Sourcery should preserve that feeling.

Following a person, opening a strange document, pulling a thread, discovering a contradiction, revisiting an old theory, or waking up to an unexpected lead should feel rewarding.

Rigor and delight are not opposites.

---

## 18. Avoid Sensationalism by Design

Interesting does not mean incriminating.

Connection does not mean conspiracy.

Mention does not mean involvement.

Sourcery should make these distinctions natural rather than relying on the user to remember them constantly.

The system should help investigators become more precise as evidence becomes more consequential.

---

## 19. Humans Own Consequential Conclusions

Agents may search, extract, correlate, propose, challenge, summarize, and investigate.

They may produce strong recommendations.

Sourcery should preserve meaningful human control over consequential external claims and publication.

Autonomy exists to increase investigative capacity, not eliminate accountability.

---

# Feature Acceptance Test

Before adding a major feature, ask:

Does this improve investigative capability?

Does it preserve or improve evidence integrity?

Does it reduce rather than increase unnecessary cognitive burden?

Can the common path remain simple?

Can the advanced path remain powerful?

Does Sourcery handle complexity that the user otherwise would?

Would using this make an investigation more enjoyable or understandable?

If the answer to several of these is no, the feature probably needs to be redesigned rather than merely implemented.
