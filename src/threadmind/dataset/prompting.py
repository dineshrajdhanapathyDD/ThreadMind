"""Prompt rendering shared by dataset generation, evaluation and inference.

Instruction phrasings are split: TRAIN_INSTRUCTIONS are used for training rows. The
benchmark uses its own phrasings (added in Stage 8) so evaluation does not reward
memorised wording.
"""
from __future__ import annotations

import random
from typing import Any, Sequence

OUTPUT_KEYS_HINT = (
    "research_question, main_claims[{claim, source_ids, evidence_status}], "
    "relationships[{source_id, target_id, relationship, explanation}], "
    "limitations[{limitation, source_ids}], contradictions[{description, source_ids}], "
    "research_progression[{step, source_id, description}], "
    "unresolved_questions[{question, source_ids}], overall_confidence"
)

RULES = (
    "Relationship labels: supports, contradicts, extends, replicates, critiques, uses_same_method, "
    "follow_up, unrelated, insufficient_evidence. Evidence status: supported, disputed, uncertain, "
    "insufficient. Overall confidence: low, moderate, high. Reference only the record IDs given below. "
    "Do not treat a citation as agreement and do not state causation from an association."
)

TRAIN_INSTRUCTIONS: tuple[str, ...] = (
    "Reconstruct the scientific knowledge in the research records below. Return only a JSON object with "
    "these keys: {keys}. {rules}",
    "You are given several research records. Identify how they relate, which claims they support, where "
    "they conflict and what remains unresolved. Answer with one JSON object using the keys {keys}. {rules}",
    "Analyse the following research records and output a structured JSON reconstruction with the keys "
    "{keys}. Ground every claim and relationship in the supplied records. {rules}",
)


def render_record(rec: dict[str, Any]) -> str:
    tag = "synthetic record" if rec.get("synthetic") else f"source: {rec.get('source_url', 'unknown')}"
    return (f"[{rec['id']}] type: {rec['record_type']} | year: {rec['year']} | {tag}\n"
            f"Title: {rec['title']}\n"
            f"Text: {rec['text']}")


def render_prompt(records: Sequence[dict[str, Any]], *, rng: random.Random | None = None,
                  split: str = "train", instruction_index: int | None = None) -> str:
    templates = TRAIN_INSTRUCTIONS
    if split != "train":
        raise ValueError("benchmark instructions are defined in Stage 8; only split='train' is available")
    if instruction_index is None:
        instruction_index = (rng or random.Random(0)).randrange(len(templates))
    instruction = templates[instruction_index].format(keys=OUTPUT_KEYS_HINT, rules=RULES)
    body = "\n\n".join(render_record(r) for r in records)
    return f"{instruction}\n\nResearch records:\n\n{body}"
