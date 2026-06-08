from __future__ import annotations

from dataclasses import dataclass

from iscan.core.config import Settings
from iscan.models.enums import (
    DECISION_SEVERITY,
    AICallPurpose,
    Decision,
    IssueType,
)
from iscan.models.job import AICallRecord, AntiFraudResult, LevelOutcome
from iscan.prompts.defaults import ANTI_FRAUD_PROMPT
from iscan.providers.base import ImagePayload
from iscan.providers.chain import ProviderChain
from iscan.services.parsing import parse_json_object


@dataclass
class AntiFraudOutput:
    result: AntiFraudResult
    records: list[AICallRecord]


def decide(score: float, issue_type: IssueType, settings: Settings) -> Decision:
    """Map a level's score + issue type to a decision."""
    if issue_type is IssueType.low_quality:
        return Decision.retake
    if score >= settings.approve_threshold:
        return Decision.approve
    if score >= settings.review_threshold:
        return Decision.review
    return Decision.reject


async def _run_ai_vision_level(
    chain: ProviderChain, images: list[ImagePayload], settings: Settings
) -> tuple[LevelOutcome, list[AICallRecord]]:
    result = await chain.complete(
        purpose=AICallPurpose.anti_fraud,
        prompt=ANTI_FRAUD_PROMPT,
        images=images,
    )
    data = parse_json_object(result.raw)

    try:
        score = float(data.get("score", 0.0))
    except (TypeError, ValueError):
        score = 0.0
    score = max(0.0, min(1.0, score))

    try:
        issue_type = IssueType(data.get("issue_type", "none"))
    except ValueError:
        issue_type = IssueType.none

    reasons = data.get("reasons") or []
    if isinstance(reasons, str):
        reasons = [reasons]

    outcome = LevelOutcome(
        name="ai_vision",
        score=score,
        decision=decide(score, issue_type, settings),
        issue_type=issue_type,
        reasons=[str(r) for r in reasons],
    )
    return outcome, result.records


# registry of available levels
_LEVELS = {"ai_vision": _run_ai_vision_level}


def available_levels() -> list[str]:
    """Names of all anti-fraud levels the admin can enable on a template."""
    return list(_LEVELS.keys())


async def run_antifraud(
    chain: ProviderChain,
    images: list[ImagePayload],
    enabled_levels: list[str],
    settings: Settings,
) -> AntiFraudOutput:
    outcomes: list[LevelOutcome] = []
    records: list[AICallRecord] = []

    for level_name in enabled_levels:
        runner = _LEVELS.get(level_name)
        if runner is None:
            continue
        outcome, level_records = await runner(chain, images, settings)
        outcomes.append(outcome)
        records.extend(level_records)

    if not outcomes:
        # No levels enabled => nothing flagged.
        return AntiFraudOutput(
            result=AntiFraudResult(
                score=1.0,
                decision=Decision.approve,
                reasons=["no anti-fraud levels enabled"],
                levels=[],
            ),
            records=records,
        )

    # Veto aggregation: most severe decision wins; score is the minimum.
    final_decision = max(outcomes, key=lambda o: DECISION_SEVERITY[o.decision]).decision
    final_score = min(o.score for o in outcomes)
    reasons = [f"[{o.name}] {r}" for o in outcomes for r in o.reasons]

    return AntiFraudOutput(
        result=AntiFraudResult(
            score=final_score,
            decision=final_decision,
            reasons=reasons,
            levels=outcomes,
        ),
        records=records,
    )
