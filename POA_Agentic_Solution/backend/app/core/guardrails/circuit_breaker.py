# Purpose: Enforces hard runtime safety caps on every case—per-case token budgets and the strict MAX 1 limit on retry_1_count, retry_2_count, retry_3_count, and agent3_loopback_count—escalating cleanly to HITL instead of allowing infinite loops or runaway LLM spend.

from __future__ import annotations

from typing import Literal

from app.schemas.state import GuardrailEvent, PoACaseState

RetryCounterName = Literal[
    "retry_1_count",
    "retry_2_count",
    "retry_3_count",
    "agent3_loopback_count",
]


class CircuitBreakerError(RuntimeError):
    """Raised when a case exceeds its token budget or retry/loopback ceiling."""


class CircuitBreaker:
    """Enforces bounded retries (MAX 1) and per-case token budgets."""

    MAX_RETRIES = 1

    @staticmethod
    def record_tokens(state: PoACaseState, stage: str, tokens_used: int) -> None:
        """Adds token usage and trips HITL escalation if the budget is exceeded."""
        state.total_tokens_used += max(0, tokens_used)
        if state.total_tokens_used > state.token_budget_limit:
            detail = (
                f"Token budget exceeded at {stage}: "
                f"{state.total_tokens_used}/{state.token_budget_limit}"
            )
            state.guardrail_events.append(
                GuardrailEvent(
                    stage=stage,
                    guardrail="circuit_breaker",
                    action="blocked",
                    detail=detail,
                )
            )
            state.requires_hitl = True
            state.hitl_reason = detail
            raise CircuitBreakerError(detail)

    @classmethod
    def can_retry(cls, state: PoACaseState, counter: RetryCounterName) -> bool:
        """Returns True only if the specified retry/loopback counter is below MAX 1."""
        return getattr(state, counter) < cls.MAX_RETRIES

    @classmethod
    def consume_retry(cls, state: PoACaseState, stage: str, counter: RetryCounterName) -> bool:
        """Increments a retry counter if allowed; otherwise escalates to HITL."""
        current = getattr(state, counter)
        if current >= cls.MAX_RETRIES:
            detail = f"Retry cap ({cls.MAX_RETRIES}) reached for {counter} at {stage}"
            state.guardrail_events.append(
                GuardrailEvent(
                    stage=stage,
                    guardrail="circuit_breaker",
                    action="blocked",
                    detail=detail,
                )
            )
            state.requires_hitl = True
            state.hitl_reason = detail
            return False

        setattr(state, counter, current + 1)
        state.guardrail_events.append(
            GuardrailEvent(
                stage=stage,
                guardrail="circuit_breaker",
                action="passed",
                detail=f"Consumed {counter} ({current + 1}/{cls.MAX_RETRIES}) at {stage}",
            )
        )
        return True