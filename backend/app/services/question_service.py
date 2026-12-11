"""Orchestrates the ask pipeline: resolve → classify → execute → evidence → answer."""

from __future__ import annotations

import logging

from starlette.concurrency import run_in_threadpool

from app.database.relate_adapter import RelateAdapter
from app.intelligence.answer_generator import (
    generate_template_answer,
    try_llm_generate,
)
from app.intelligence.evidence import collect_evidence
from app.intelligence.query_planner import execute_plan
from app.intelligence.question_classifier import (
    classify_question,
    pick_primary_entity,
    resolve_entities,
    validate_intent,
)
from app.models.enums import QuestionIntent
from app.models.schemas import (
    AskEntityReference,
    AskResponse,
    AskResultItem,
)

logger = logging.getLogger(__name__)

UNSUPPORTED_ANSWER = (
    "I could not find enough connected information in the current workspace "
    "to answer that reliably."
)


class QuestionService:
    def __init__(self, db: RelateAdapter) -> None:
        self._db = db

    async def ask(self, question: str) -> AskResponse:
        question = question.strip()

        # 1) Entity resolution + classification (deterministic, always)
        entities = await run_in_threadpool(resolve_entities, question, self._db)
        classified = classify_question(question, entities)

        # 2) Validate intent against available entities
        ok, reason = validate_intent(classified)
        if classified.intent == QuestionIntent.UNSUPPORTED or not ok:
            return AskResponse(
                question=question,
                answer=UNSUPPORTED_ANSWER,
                intent=QuestionIntent.UNSUPPORTED.value,
                classifier_method="deterministic",
                answer_method="template",
                entities=[],
                results=[],
                evidence=[],
                confidence=0.0,
                notes=[reason] if reason else ["No matching intent was detected."],
            )

        # 3) Execute the allowlisted query template
        execution = await run_in_threadpool(
            execute_plan,
            self._db,
            classified.intent,
            classified.entities,
            question,
        )

        # 4) Collect evidence
        evidence = collect_evidence(execution)

        # 5) Generate answer
        answer_text, answer_method, generation_notes = await self._generate_answer(
            question, classified.intent, classified.entities, execution
        )

        # 6) Confidence
        confidence = self._compute_confidence(
            base=classified.confidence,
            execution_has_rows=any(s.rows for s in execution.sections),
            has_evidence=bool(evidence),
        )

        primary = pick_primary_entity(classified.intent, classified.entities)
        entity_refs = [
            AskEntityReference(id=e.entity_id, name=e.name, type=e.entity_type.value)
            for e in ([primary] if primary else classified.entities)
        ]

        notes = list(execution.notes) + generation_notes

        return AskResponse(
            question=question,
            answer=answer_text,
            intent=classified.intent.value,
            classifier_method="deterministic",
            answer_method=answer_method,
            entities=entity_refs,
            results=[
                AskResultItem(category=s.category, label=s.label, rows=s.rows)
                for s in execution.sections
            ],
            evidence=evidence,
            confidence=confidence,
            notes=notes,
        )

    async def _generate_answer(
        self,
        question: str,
        intent: QuestionIntent,
        entities,
        execution,
    ) -> tuple[str, str, list[str]]:
        llm_answer, llm_error = await try_llm_generate(question, intent, execution)

        if llm_answer:
            return llm_answer, "llm", []

        template_answer = generate_template_answer(intent, entities, execution)
        notes: list[str] = []
        if llm_error and "not set" not in llm_error:
            notes.append(f"LLM unavailable — using template answer. {llm_error}")
        return template_answer, "template", notes

    @staticmethod
    def _compute_confidence(
        base: float,
        execution_has_rows: bool,
        has_evidence: bool,
    ) -> float:
        if not execution_has_rows:
            return min(0.4, base * 0.5)
        if not has_evidence:
            return min(0.7, base * 0.85)
        return base