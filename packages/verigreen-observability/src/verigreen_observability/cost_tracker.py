"""Per-run token and USD FinOps tracker across Investigator and Skeptic models."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelUsageRecord:
    """Token and estimated USD cost for a single model invocation."""

    model_id: str
    role: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


@dataclass
class RunCostLedger:
    """Accumulates FinOps usage across one underwriting application run."""

    application_id: str
    records: list[ModelUsageRecord] = field(default_factory=list)

    def add_usage(
        self,
        model_id: str,
        role: str,
        input_tokens: int,
        output_tokens: int,
        cost_usd: float,
    ) -> None:
        self.records.append(
            ModelUsageRecord(
                model_id=model_id,
                role=role,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=cost_usd,
            )
        )

    @property
    def total_cost_usd(self) -> float:
        return round(sum(r.cost_usd for r in self.records), 6)
