"""Controlled vocabularies shared by the generator, validator and evaluator."""
from __future__ import annotations

RELATIONSHIP_LABELS: tuple[str, ...] = (
    "supports",
    "contradicts",
    "extends",
    "replicates",
    "critiques",
    "uses_same_method",
    "follow_up",
    "unrelated",
    "insufficient_evidence",
)

# Meaning of each evidence status (also stated in config/blueprint.md):
#   supported    - a supplied record reports a direct measurement for the claim and no
#                  supplied record contradicts it.
#   disputed     - supplied records report conflicting measurements for the claim.
#   uncertain    - the claim is reported with stated caveats (small sample, single run,
#                  hypothesis or opinion) so it is not yet established.
#   insufficient - no supplied record provides direct evidence (citation only,
#                  correlation offered as causation, or results not reported).
EVIDENCE_STATUSES: tuple[str, ...] = ("supported", "disputed", "uncertain", "insufficient")

CONFIDENCE_LEVELS: tuple[str, ...] = ("low", "moderate", "high")

RECORD_TYPES: tuple[str, ...] = (
    "paper_abstract",
    "experimental_report",
    "scientific_discussion",
    "follow_up_study",
    "research_review",
    "citation_note",
    "preprint_announcement",
)

CATEGORIES: tuple[str, ...] = (
    "relationship_linking",
    "claim_evidence_extraction",
    "conflicting_findings",
    "limitations_follow_up",
    "missing_evidence_uncertainty",
)

DOMAINS: tuple[str, ...] = (
    "artificial_intelligence",
    "machine_learning",
    "computer_science",
    "environmental_science",
    "physics",
    "biology",
    "interdisciplinary",
)

COMPLETION_KEYS: tuple[str, ...] = (
    "research_question",
    "main_claims",
    "relationships",
    "limitations",
    "contradictions",
    "research_progression",
    "unresolved_questions",
    "overall_confidence",
)
