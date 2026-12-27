"""Side-effect-free decisions for one pass of the retrieval loop."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReviewPlan:
    """None means self-grading was disabled. Keep diagnostics even at the last round."""

    can_continue: bool
    sufficient: bool | None
    tier: str

    @property
    def needs_critique(self) -> bool:
        # An adverse document grade already determines the correction to make.
        return self.can_continue and self.sufficient is not False

    @property
    def correction(self) -> dict[str, str] | None:
        if self.sufficient is not False:
            return None
        if self.tier == "irrelevant":
            return {"reason": "crag_irrelevant", "action": "expand_topk"}
        return {"reason": "crag_insufficient", "action": "rewrite_and_retrieve"}

    def continue_after(self, *, critique_sufficient: bool) -> bool:
        return self.can_continue and (self.sufficient is False or not critique_sufficient)


def retrieval_input(question: str, current: str, round_index: int, level: str) -> str:
    """Moderate first passes use the literal question even if a rewrite was proposed."""
    if round_index == 0 and level == "moderate" and str(question or "").strip():
        return str(question).strip()
    return current
