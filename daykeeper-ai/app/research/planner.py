"""Research planner: convert one broad question into focused searches."""

from __future__ import annotations

import json
import re
from pydantic import BaseModel, Field



class ResearchSubQuestion(BaseModel):
    question: str = Field(min_length=5, max_length=500)
    purpose: str = Field(min_length=3, max_length=500)


class ResearchPlan(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    scope: str = Field(min_length=10, max_length=1500)
    subquestions: list[ResearchSubQuestion] = Field(min_length=2, max_length=6)


def _parse_json(content: object) -> dict:
    if not isinstance(content, str):
        content = str(content)
    value = content.strip()
    value = re.sub(r"^```(?:json)?\s*|\s*```$", "", value, flags=re.IGNORECASE)
    start = value.find("{")
    end = value.rfind("}")
    if start < 0 or end < start:
        raise ValueError("The research planner did not return a JSON object.")
    parsed = json.loads(value[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("The research planner returned an invalid plan.")
    return parsed


class ResearchPlanner:
    @staticmethod
    def create_plan(question: str) -> ResearchPlan:
        prompt = f"""You are the research planner for Daykeeper.
Break the user's research question into 3 to 5 focused, non-duplicate search questions.
Cover definitions/background, current evidence, primary or academic evidence, and important limitations where relevant.
Do not answer the research question. Produce a search plan only.
Return only valid JSON with this shape:
{{"title":"short report title","scope":"what the research will and will not cover","subquestions":[{{"question":"focused searchable question","purpose":"why this search matters"}}]}}

USER RESEARCH QUESTION:
{question}
"""
        from app.services.llm_service import get_llm

        result = get_llm().invoke(prompt)
        plan = ResearchPlan.model_validate(_parse_json(result.content))
        # Avoid excessive repeated queries and keep the plan small and predictable.
        seen: set[str] = set()
        unique = []
        for item in plan.subquestions:
            key = re.sub(r"\W+", " ", item.question.lower()).strip()
            if key and key not in seen:
                seen.add(key)
                unique.append(item)
        if len(unique) < 2:
            raise ValueError("The planner produced fewer than two distinct research questions.")
        plan.subquestions = unique[:5]
        return plan
