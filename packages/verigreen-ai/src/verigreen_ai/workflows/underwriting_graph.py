"""Five-phase LangGraph underwriting workflow with cross-model Skeptic, Z3 gate, and HITL interrupt."""

from __future__ import annotations

import asyncio
import json
import math
import threading
from collections.abc import AsyncIterator, Callable, Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from verigreen_ai.llm.factory import ModelRoutingConfig, assert_distinct_models, try_init_chat_model
from verigreen_ai.mcp.ontology_client import AutoOntologyMCPClient
from verigreen_ai.ml.scorer import score_applicant_off_context
from verigreen_ai.prompts.loader import load_prompt
from verigreen_ai.workflows.state import UnderwritingState
from verigreen_ai.workflows.switch_simulator import evaluate_green_switch_scenario
from verigreen_db.repositories import InMemoryREALedgerRepository, REALedgerRepository
from verigreen_domain.policy.switches import apply_green_switches
from verigreen_domain.policy.z3_gate import PolicyInput, evaluate_green_covenants
from verigreen_domain.skeptic.rules import BillForensicInput, evaluate_bill_forensics
from verigreen_guards.content_filter import check_evidence_coverage
from verigreen_guards.input_guard import scan_application_text_fields
from verigreen_guards.output_guard import redact_pii
from verigreen_observability.cost_tracker import RunCostLedger
from verigreen_observability.logger import get_logger
from verigreen_observability.tracer import get_otel_handles, trace_underwriting_step

_LOG = get_logger("verigreen.langgraph")
OntologyLookup = Callable[[str, str], dict[str, Any]]


def _finite(raw: Any, default: float) -> float:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return default
    return val if math.isfinite(val) else default


def _invoke_optional_model_cost(
    *,
    model_id: str,
    role: str,
    system_prompt: str,
    summary_input: str,
    ledger: RunCostLedger,
) -> None:
    """Invoke live LangChain model only if API credentials exist; log honest 0 usage otherwise."""
    model = try_init_chat_model(model_id, temperature=0.0)
    if model is None:
        ledger.add_usage(
            model_id=model_id,
            role=role,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
        )
        return
    try:
        resp = model.invoke(
            [
                ("system", system_prompt),
                ("human", redact_pii(summary_input)),
            ]
        )
        usage = getattr(resp, "usage_metadata", None) or {}
        in_tok = int(usage.get("input_tokens", 0))
        out_tok = int(usage.get("output_tokens", 0))
        est_cost = round((in_tok * 0.0000005) + (out_tok * 0.0000015), 6)
        ledger.add_usage(
            model_id=model_id,
            role=role,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cost_usd=est_cost,
        )
    except Exception:
        ledger.add_usage(
            model_id=model_id,
            role=role,
            input_tokens=0,
            output_tokens=0,
            cost_usd=0.0,
        )


@lru_cache(maxsize=4)
def _load_country_baselines(path_str: str, mtime_ns: int) -> dict[str, dict[str, Any]]:
    del mtime_ns
    path = Path(path_str)
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        return {}
    return {
        str(row["iso3"]).strip().upper(): row
        for row in rows
        if isinstance(row, dict) and row.get("iso3")
    }


def _default_ontology_lookup(repo_root: Path) -> OntologyLookup:
    ont_yaml = repo_root / "docs" / "ontology" / "verigreen_ossie.yaml"
    client = AutoOntologyMCPClient(repo_root=repo_root) if ont_yaml.is_file() else None
    quad_path = repo_root / "data" / "processed" / "country_latest_quadrant.json"

    def _lookup(iso3: str, industry_isic: str) -> dict[str, Any]:
        if client is not None:
            return client.ask_country_baseline(iso3, industry_isic)
        mtime = quad_path.stat().st_mtime_ns if quad_path.is_file() else 0
        baselines = _load_country_baselines(str(quad_path), mtime)
        row = baselines.get(iso3.upper(), {})
        return {
            "country_iso3": iso3.upper(),
            "industry_isic": industry_isic,
            "verigreen_quadrant": row.get("verigreen_quadrant", "Underserved Green Alpha"),
            "quadrant_id": row.get("quadrant_id", "underserved_green_alpha"),
            "findex_account_pct": row.get("findex_account_pct"),
            "ext_ember_gco2_per_kwh": row.get("ext_ember_gco2_per_kwh"),
            "ext_unep_dmc_per_gdp": row.get("ext_unep_dmc_per_gdp"),
            "source_mode": "certified_baseline_snapshot",
        }

    return _lookup


def build_underwriting_graph(
    *,
    repo: REALedgerRepository,
    repo_root: Path | None = None,
    checkpointer: Any | None = None,
    ontology_lookup: OntologyLookup | None = None,
    allow_eval_score_override: bool = False,
) -> Any:
    """Compile the 5-phase LangGraph underwriting StateGraph with HITL interrupt()."""
    root = (repo_root or Path.cwd()).resolve()
    lookup_fn = ontology_lookup or _default_ontology_lookup(root)
    active_checkpointer = checkpointer or InMemorySaver()
    _, _, decision_counter = get_otel_handles()

    def plan_node(state: UnderwritingState) -> dict[str, Any]:
        cfg = ModelRoutingConfig.from_env()
        inv_model = state.get("investigator_model") or cfg.investigator_model
        sk_model = state.get("skeptic_model") or cfg.skeptic_model
        assert_distinct_models(inv_model, sk_model)

        app_id = state.get("application_id") or f"app_{uuid4().hex[:12]}"
        agent_id = state.get("agent_id") or f"agent_{uuid4().hex[:8]}"
        iso3 = str(state.get("country_iso3") or "NGA").strip().upper() or "NGA"
        isic = str(state.get("industry_isic") or "C10_AGRO_COLDCHAIN").strip()
        call_id = f"plan_{uuid4().hex[:8]}"

        ev = repo.append_event(
            application_id=app_id,
            event_type="INGESTED",
            agent_id=agent_id,
            execution_id=call_id,
            evidence_call_ids=[call_id],
            payload={
                "country_iso3": iso3,
                "industry_isic": isic,
                "loan_tier": state.get("loan_tier", "micro"),
                "submitted_artifacts": list(state.get("submitted_artifacts", [])),
            },
        )
        return {
            "application_id": app_id,
            "agent_id": agent_id,
            "country_iso3": iso3,
            "industry_isic": isic,
            "investigator_model": inv_model,
            "skeptic_model": sk_model,
            "skeptic_verdict": "PENDING",
            "final_decision": "PENDING",
            "human_consented": False,
            "record_hash": ev.record_hash,
            "evidence_call_ids": [call_id],
            "phase_trace": [{"phase": "PLAN", "status": "ok", "call_id": call_id}],
        }

    def execute_node(state: UnderwritingState) -> dict[str, Any]:
        prompt = load_prompt("extract_proof", version="v1_0")
        raw_app = dict(state.get("raw_application") or {})
        ocr_text = str(state.get("ocr_text") or raw_app.get("ocr_text") or "")
        injection_hits = scan_application_text_fields(raw_app | {"ocr_text": ocr_text})

        rev = max(_finite(raw_app.get("monthly_verified_revenue_usd"), 1800.0), 1.0)
        energy_usd = max(_finite(raw_app.get("energy_spend_usd"), 150.0), 0.0)
        declared_total = max(_finite(raw_app.get("declared_total_usd"), energy_usd), 0.0)
        unit_tariff = _finite(raw_app.get("unit_tariff_usd"), 0.12)
        kwh = _finite(
            raw_app.get("kwh"),
            round(declared_total / unit_tariff, 4) if unit_tariff > 0 else 0.0,
        )
        server_today = datetime.now(UTC).date()
        server_today_iso = server_today.isoformat()
        default_bill_end_iso = (server_today - timedelta(days=5)).isoformat()
        default_issue_date_iso = (server_today - timedelta(days=2)).isoformat()
        extracted_proof = {
            "prompt_version": prompt.version,
            "kwh": kwh,
            "unit_tariff_usd": unit_tariff,
            "fixed_charges_usd": _finite(raw_app.get("fixed_charges_usd"), 0.0),
            "taxes_usd": _finite(raw_app.get("taxes_usd"), 0.0),
            "declared_total_usd": declared_total,
            "claimed_solar_share_pct": _finite(raw_app.get("claimed_solar_share_pct"), 0.0),
            "diesel_receipts_usd": _finite(raw_app.get("diesel_receipts_usd"), 0.0),
            "energy_spend_usd": energy_usd,
            "monthly_verified_revenue_usd": rev,
            "bill_end_iso": str(raw_app.get("bill_end_iso") or default_bill_end_iso),
            "issue_date_iso": str(raw_app.get("issue_date_iso") or default_issue_date_iso),
            "today_iso": server_today_iso,
            "has_editing_software_exif": bool(raw_app.get("has_editing_software_exif", False)),
            "has_storage_battery": bool(raw_app.get("has_storage_battery", False)),
            "ocr_prompt_injection_hits": injection_hits,
        }

        ml_solar_pct = float(extracted_proof["claimed_solar_share_pct"])
        ml_energy_usd = energy_usd
        switch_boost = 0.0
        selected_switches = [str(s) for s in list(state.get("selected_switch_ids") or [])]
        if selected_switches:
            switched = apply_green_switches(
                industry_isic=state["industry_isic"],
                switch_ids=selected_switches,
                claimed_solar_share_pct=ml_solar_pct,
                energy_spend_usd=ml_energy_usd,
                diesel_receipts_usd=float(extracted_proof["diesel_receipts_usd"]),
            )
            ml_solar_pct = switched.claimed_solar_share_pct
            ml_energy_usd = switched.energy_spend_usd
            switch_boost = switched.green_score_delta
            extracted_proof["adjusted_solar_share_pct"] = ml_solar_pct
            extracted_proof["adjusted_energy_spend_usd"] = ml_energy_usd
            extracted_proof["selected_switch_ids"] = list(switched.selected_switch_ids)

        ml_payload = {
            "country_iso3": state["country_iso3"],
            "claimed_solar_share_pct": ml_solar_pct,
            "monthly_verified_revenue_usd": rev,
            "energy_spend_usd": ml_energy_usd,
            "switch_green_score_boost": switch_boost,
        }
        ml_scoring = score_applicant_off_context(ml_payload, root=root)
        ml_call_id = str(ml_scoring["execution_id"])

        cost_ledger = RunCostLedger(application_id=state["application_id"])
        _invoke_optional_model_cost(
            model_id=state["investigator_model"],
            role="investigator_extract_ml",
            system_prompt=prompt.system,
            summary_input=ocr_text or f"{state['country_iso3']} utility proof",
            ledger=cost_ledger,
        )

        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="ML_SCORED",
            agent_id=state["agent_id"],
            execution_id=ml_call_id,
            evidence_call_ids=[ml_call_id],
            payload={
                "access_prob": ml_scoring["access_prob"],
                "green_score": ml_scoring["green_score"],
                "scoring_mode": ml_scoring["scoring_mode"],
                "injection_detected": bool(injection_hits),
            },
        )
        return {
            "extracted_proof": extracted_proof,
            "ml_scoring": ml_scoring,
            "record_hash": ev.record_hash,
            "cost_summary": {
                "total_cost_usd": cost_ledger.total_cost_usd,
                "records": [r.__dict__ for r in cost_ledger.records],
            },
            "evidence_call_ids": [ml_call_id],
            "phase_trace": [
                {
                    "phase": "EXECUTE",
                    "status": "ok",
                    "call_id": ml_call_id,
                    "access_prob": ml_scoring["access_prob"],
                    "green_score": ml_scoring["green_score"],
                }
            ],
        }

    def analyze_node(state: UnderwritingState) -> dict[str, Any]:
        prompt = load_prompt("analyze_underwriting", version="v1_0")
        iso3 = state["country_iso3"]
        isic = state["industry_isic"]
        ontology_ctx = lookup_fn(iso3, isic)
        ml_res = state.get("ml_scoring") or {}
        call_id = str(ontology_ctx.get("evidence_call_id") or f"ontology_chk_{uuid4().hex[:8]}")

        drivers = ", ".join(
            str(d.get("display_name", d.get("feature")))
            for d in list(ml_res.get("top_5_shap_drivers") or [])[:3]
        )
        raw_memo = (
            f"Sovereign quadrant: {ontology_ctx.get('verigreen_quadrant')} ({iso3}). "
            f"Financial access probability {float(ml_res.get('access_prob', 0.0)):.2f}, "
            f"resource efficiency score {float(ml_res.get('green_score', 0.0)):.1f}/100 "
            f"(citations: {ml_res.get('execution_id')}, {call_id}; prompt v{prompt.version}). "
            f"Primary drivers: {drivers or 'country baseline priors'}."
        )
        safe_memo = redact_pii(raw_memo)

        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="ONTOLOGY_QUERIED",
            agent_id=state["agent_id"],
            execution_id=call_id,
            evidence_call_ids=[call_id],
            payload={
                "country_iso3": iso3,
                "quadrant_id": ontology_ctx.get("quadrant_id"),
                "memo_preview": safe_memo[:240],
            },
        )
        return {
            "ontology_context": ontology_ctx,
            "analysis_memo": safe_memo,
            "record_hash": ev.record_hash,
            "evidence_call_ids": [call_id],
            "phase_trace": [{"phase": "ANALYZE", "status": "ok", "call_id": call_id}],
        }

    def skeptic_challenge_node(state: UnderwritingState) -> dict[str, Any]:
        sk_prompt = load_prompt("skeptic_challenge", version="v1_0")
        proof = dict(state.get("extracted_proof") or {})
        raw_app = dict(state.get("raw_application") or {})
        phash = state.get("document_phash") or raw_app.get("proof_phash")
        embedding = raw_app.get("proof_embedding")

        phash_owner_id = state.get("parent_verified_application_id") or state["application_id"]
        is_dup, phash_sim = repo.check_and_register_proof_phash(
            str(phash) if phash is not None else None,
            embedding=embedding,
            current_application_id=phash_owner_id,
        )

        fallback_today = datetime.now(UTC).date()
        forensic_verdict = evaluate_bill_forensics(
            BillForensicInput(
                kwh=float(proof.get("kwh", 0.0)),
                unit_tariff_usd=float(proof.get("unit_tariff_usd", 0.12)),
                fixed_charges_usd=float(proof.get("fixed_charges_usd", 0.0)),
                taxes_usd=float(proof.get("taxes_usd", 0.0)),
                declared_total_usd=float(proof.get("declared_total_usd", 0.0)),
                monthly_verified_revenue_usd=float(proof.get("monthly_verified_revenue_usd", 1.0)),
                claimed_solar_share_pct=float(proof.get("claimed_solar_share_pct", 0.0)),
                diesel_receipts_usd=float(proof.get("diesel_receipts_usd", 0.0)),
                energy_spend_usd=float(proof.get("energy_spend_usd", 0.0)),
                is_duplicate_replay=is_dup,
                phash_similarity=phash_sim,
                bill_end_iso=str(
                    proof.get("bill_end_iso") or (fallback_today - timedelta(days=5)).isoformat()
                ),
                issue_date_iso=str(
                    proof.get("issue_date_iso") or (fallback_today - timedelta(days=2)).isoformat()
                ),
                today_iso=str(proof.get("today_iso") or fallback_today.isoformat()),
                has_editing_software_exif=bool(proof.get("has_editing_software_exif", False)),
                has_storage_battery=bool(proof.get("has_storage_battery", False)),
            )
        )

        sk_ledger = RunCostLedger(application_id=state["application_id"])
        existing_records = list((state.get("cost_summary") or {}).get("records") or [])
        _invoke_optional_model_cost(
            model_id=state["skeptic_model"],
            role="skeptic_challenge",
            system_prompt=sk_prompt.system,
            summary_input=f"Skeptic review {state['country_iso3']} rules={forensic_verdict.triggered_rules}",
            ledger=sk_ledger,
        )
        prior_cost = float((state.get("cost_summary") or {}).get("total_cost_usd") or 0.0)
        combined_cost = round(prior_cost + sk_ledger.total_cost_usd, 6)

        rules_hit = list(forensic_verdict.triggered_rules)
        findings = [redact_pii(item) for item in forensic_verdict.findings]
        injection_hits = list(proof.get("ocr_prompt_injection_hits") or [])
        if injection_hits:
            rules_hit.append("SK_PROMPT_INJECTION")
            findings.append("Embedded prompt-injection pattern detected inside uploaded text.")

        survived = (forensic_verdict.skeptic_status == "SURVIVED") and (not injection_hits)
        skeptic_status: Literal["SURVIVED", "REFUTED"] = "SURVIVED" if survived else "REFUTED"
        call_id = f"skeptic_chk_{uuid4().hex[:8]}"

        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="SKEPTIC_VERIFIED" if survived else "SKEPTIC_REFUTED",
            agent_id=state["agent_id"],
            execution_id=call_id,
            evidence_call_ids=[call_id],
            payload={
                "skeptic_model": state["skeptic_model"],
                "skeptic_verdict": skeptic_status,
                "rules_hit": rules_hit,
            },
        )
        return {
            "skeptic_verdict": skeptic_status,
            "skeptic_rule_hits": rules_hit,
            "skeptic_findings": findings,
            "record_hash": ev.record_hash,
            "cost_summary": {
                "total_cost_usd": combined_cost,
                "records": existing_records + [r.__dict__ for r in sk_ledger.records],
            },
            "evidence_call_ids": [call_id],
            "phase_trace": [
                {
                    "phase": "SKEPTIC_CHALLENGE",
                    "status": skeptic_status,
                    "call_id": call_id,
                    "rules_hit": rules_hit,
                }
            ],
        }

    def coverage_gap_and_z3_finalize_gate_node(
        state: UnderwritingState,
    ) -> Command[Literal["human_consent_node", "__end__"]]:
        loan_tier = str(state.get("loan_tier") or "micro")
        submitted = list(state.get("submitted_artifacts") or [])
        complete, missing = check_evidence_coverage(submitted, loan_tier=loan_tier)
        if not complete:
            call_id = f"guard_cov_{uuid4().hex[:8]}"
            ev = repo.append_event(
                application_id=state["application_id"],
                event_type="SKEPTIC_REFUTED",
                agent_id=state["agent_id"],
                execution_id=call_id,
                evidence_call_ids=[call_id],
                payload={"reason": "MISSING_EVIDENCE", "missing_artifacts": missing},
            )
            decision_counter.add(1, {"decision": "MISSING_EVIDENCE"})
            return Command(
                goto=END,
                update={
                    "missing_artifacts": missing,
                    "skeptic_verdict": "INCOMPLETE",
                    "z3_result": {
                        "z3_status": "SKIPPED",
                        "approved_eligible": False,
                        "green_rate_discount_bps": 0,
                        "approved_rate_bps": 1800,
                        "violated_covenants": [],
                    },
                    "final_decision": "MISSING_EVIDENCE",
                    "record_hash": ev.record_hash,
                    "evidence_call_ids": [call_id],
                    "phase_trace": [
                        {
                            "phase": "FINALIZE_GATE",
                            "status": "MISSING_EVIDENCE",
                            "missing_artifacts": missing,
                            "call_id": call_id,
                        }
                    ],
                },
            )

        raw_app = dict(state.get("raw_application") or {})
        proof = dict(state.get("extracted_proof") or {})
        ml_res = dict(state.get("ml_scoring") or {})
        rev = max(_finite(raw_app.get("monthly_verified_revenue_usd"), 1800.0), 1.0)
        energy_usd = max(
            _finite(proof.get("adjusted_energy_spend_usd", raw_app.get("energy_spend_usd")), 150.0),
            0.0,
        )
        ml_green_score = _finite(ml_res.get("green_score"), 60.0)
        green_score = (
            _finite(raw_app.get("green_efficiency_score"), ml_green_score)
            if allow_eval_score_override
            else ml_green_score
        )
        skeptic_ok = state.get("skeptic_verdict") == "SURVIVED"

        z3_res = evaluate_green_covenants(
            PolicyInput(
                requested_loan_usd=_finite(raw_app.get("requested_loan_usd"), 1200.0),
                monthly_verified_revenue_usd=rev,
                existing_monthly_debt_usd=_finite(raw_app.get("existing_monthly_debt_usd"), 100.0),
                access_prob=_finite(ml_res.get("access_prob"), 0.70),
                green_efficiency_score=green_score,
                energy_intensity_ratio=energy_usd / rev,
                skeptic_survived=skeptic_ok,
            )
        )
        z3_call_id = f"z3_proof_{uuid4().hex[:8]}"
        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="Z3_PROVED",
            agent_id=state["agent_id"],
            execution_id=z3_call_id,
            evidence_call_ids=[z3_call_id],
            payload=dict(z3_res),
        )

        prior_calls = list(state.get("evidence_call_ids") or [])
        all_calls_count = len(prior_calls) + 1
        gate_passes = (
            skeptic_ok
            and z3_res["z3_status"] == "SAT"
            and z3_res["approved_eligible"] is True
            and not missing
            and all_calls_count >= 3
        )

        if gate_passes:
            decision_counter.add(1, {"decision": "AWAITING_CONSENT"})
            return Command(
                goto="human_consent_node",
                update={
                    "missing_artifacts": [],
                    "z3_result": dict(z3_res),
                    "final_decision": "AWAITING_CONSENT",
                    "record_hash": ev.record_hash,
                    "evidence_call_ids": [z3_call_id],
                    "phase_trace": [
                        {
                            "phase": "FINALIZE_GATE",
                            "status": "AWAITING_CONSENT",
                            "z3_status": "SAT",
                            "call_id": z3_call_id,
                        }
                    ],
                },
            )

        decision_counter.add(1, {"decision": "REJECTED"})
        return Command(
            goto=END,
            update={
                "missing_artifacts": [],
                "z3_result": dict(z3_res),
                "final_decision": "REJECTED",
                "record_hash": ev.record_hash,
                "evidence_call_ids": [z3_call_id],
                "phase_trace": [
                    {
                        "phase": "FINALIZE_GATE",
                        "status": "REJECTED",
                        "z3_status": z3_res["z3_status"],
                        "violated_covenants": z3_res["violated_covenants"],
                        "call_id": z3_call_id,
                    }
                ],
            },
        )

    def human_consent_node(
        state: UnderwritingState,
    ) -> Command[Literal["commit_disbursement_node", "reject_consent_node"]]:
        z3_res = dict(state.get("z3_result") or {})
        decision = interrupt(
            {
                "application_id": state["application_id"],
                "question": "Confirm and sign this green working-capital offer?",
                "approved_rate_bps": z3_res.get("approved_rate_bps"),
                "green_rate_discount_bps": z3_res.get("green_rate_discount_bps"),
            }
        )
        approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
        raw_switches = decision.get("selected_switch_ids") if isinstance(decision, dict) else None
        switch_ids = (
            [str(s) for s in raw_switches]
            if raw_switches is not None
            else list(state.get("selected_switch_ids") or [])
        )
        if approved:
            return Command(
                goto="commit_disbursement_node",
                update={"human_consented": True, "selected_switch_ids": switch_ids},
            )
        return Command(goto="reject_consent_node", update={"human_consented": False})

    def commit_disbursement_node(state: UnderwritingState) -> dict[str, Any]:
        # Hard non-bypassable server-side invariant check (ADR-002)
        z3_res = dict(state.get("z3_result") or {})
        ml_scoring = dict(state.get("ml_scoring") or {})
        proof = dict(state.get("extracted_proof") or {})
        calls = list(state.get("evidence_call_ids") or [])
        if (
            state.get("skeptic_verdict") != "SURVIVED"
            or z3_res.get("z3_status") != "SAT"
            or bool(state.get("missing_artifacts"))
            or len(calls) < 3
            or state.get("human_consented") is not True
        ):
            raise PermissionError("finalize_disbursement blocked by server-side safety invariant.")

        raw_app = dict(state.get("raw_application") or {})
        raw_switch_ids = [str(s) for s in list(state.get("selected_switch_ids") or [])]
        normalized = apply_green_switches(
            industry_isic=state["industry_isic"],
            switch_ids=raw_switch_ids,
            claimed_solar_share_pct=_finite(raw_app.get("claimed_solar_share_pct"), 0.0),
            energy_spend_usd=_finite(raw_app.get("energy_spend_usd"), 150.0),
            diesel_receipts_usd=_finite(raw_app.get("diesel_receipts_usd"), 0.0),
        )
        switch_ids = list(normalized.selected_switch_ids)
        proven_switches = [str(s) for s in list(proof.get("selected_switch_ids") or [])]
        disbursed_payload: dict[str, Any] = {
            "requested_loan_usd": _finite(raw_app.get("requested_loan_usd"), 1200.0),
            "approved_rate_bps": z3_res["approved_rate_bps"],
            "green_rate_discount_bps": z3_res["green_rate_discount_bps"],
            "selected_switch_ids": switch_ids,
        }
        new_evidence_calls: list[str] = []
        if switch_ids != proven_switches:
            switched_eval = evaluate_green_switch_scenario(
                country_iso3=state["country_iso3"],
                industry_isic=state["industry_isic"],
                selected_switch_ids=switch_ids,
                requested_loan_usd=_finite(raw_app.get("requested_loan_usd"), 1200.0),
                monthly_verified_revenue_usd=_finite(
                    raw_app.get("monthly_verified_revenue_usd"), 1800.0
                ),
                existing_monthly_debt_usd=_finite(raw_app.get("existing_monthly_debt_usd"), 100.0),
                energy_spend_usd=_finite(raw_app.get("energy_spend_usd"), 150.0),
                claimed_solar_share_pct=_finite(raw_app.get("claimed_solar_share_pct"), 0.0),
                diesel_receipts_usd=_finite(raw_app.get("diesel_receipts_usd"), 0.0),
                skeptic_survived=True,
                repo_root=root,
                include_shap=True,
            )
            z3_res = dict(switched_eval["z3_result"])
            if z3_res.get("z3_status") != "SAT" or z3_res.get("approved_eligible") is not True:
                raise PermissionError("Switched covenant check failed Z3 formal gate.")
            ml_scoring = dict(switched_eval["ml_scoring"])
            switch_ids = list(switched_eval["selected_switch_ids"])
            ml_call_id = str(ml_scoring.get("execution_id") or f"ml_sw_{uuid4().hex[:8]}")
            z3_sw_call_id = f"z3_sw_{uuid4().hex[:8]}"
            repo.append_event(
                application_id=state["application_id"],
                event_type="Z3_PROVED",
                agent_id=state["agent_id"],
                execution_id=z3_sw_call_id,
                evidence_call_ids=[ml_call_id, z3_sw_call_id],
                payload={**z3_res, "selected_switch_ids": switch_ids},
            )
            new_evidence_calls.extend([ml_call_id, z3_sw_call_id])
            calls.extend([ml_call_id, z3_sw_call_id])
            proof["adjusted_solar_share_pct"] = switched_eval["adjusted_solar_share_pct"]
            proof["adjusted_energy_spend_usd"] = switched_eval["adjusted_energy_spend_usd"]
            proof["selected_switch_ids"] = switch_ids
            disbursed_payload.update(
                {
                    "approved_rate_bps": z3_res["approved_rate_bps"],
                    "green_rate_discount_bps": z3_res["green_rate_discount_bps"],
                    "selected_switch_ids": switch_ids,
                    "adjusted_solar_share_pct": switched_eval["adjusted_solar_share_pct"],
                    "adjusted_energy_spend_usd": switched_eval["adjusted_energy_spend_usd"],
                }
            )
        elif switch_ids:
            disbursed_payload.update(
                {
                    "adjusted_solar_share_pct": proof.get(
                        "adjusted_solar_share_pct", normalized.claimed_solar_share_pct
                    ),
                    "adjusted_energy_spend_usd": proof.get(
                        "adjusted_energy_spend_usd", normalized.energy_spend_usd
                    ),
                }
            )

        call_id = f"rea_disb_{uuid4().hex[:8]}"
        new_evidence_calls.append(call_id)
        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="DISBURSED",
            agent_id=state["agent_id"],
            execution_id=call_id,
            evidence_call_ids=[*calls, call_id],
            payload=disbursed_payload,
        )
        decision_counter.add(1, {"decision": "APPROVED"})
        _LOG.info(
            "Committed DISBURSED REA event",
            extra={"application_id": state["application_id"], "execution_id": call_id},
        )
        return {
            "final_decision": "APPROVED",
            "z3_result": z3_res,
            "ml_scoring": ml_scoring,
            "extracted_proof": proof,
            "selected_switch_ids": switch_ids,
            "record_hash": ev.record_hash,
            "evidence_call_ids": new_evidence_calls,
            "phase_trace": [{"phase": "DISBURSED", "status": "APPROVED", "call_id": call_id}],
        }

    def reject_consent_node(state: UnderwritingState) -> dict[str, Any]:
        call_id = f"consent_decl_{uuid4().hex[:8]}"
        ev = repo.append_event(
            application_id=state["application_id"],
            event_type="SKEPTIC_REFUTED",
            agent_id=state["agent_id"],
            execution_id=call_id,
            evidence_call_ids=[call_id],
            payload={"reason": "BORROWER_DECLINED_CONSENT"},
        )
        decision_counter.add(1, {"decision": "REJECTED_CONSENT"})
        return {
            "application_id": state["application_id"],
            "final_decision": "REJECTED",
            "record_hash": ev.record_hash,
            "evidence_call_ids": [call_id],
            "phase_trace": [{"phase": "CONSENT", "status": "DECLINED", "call_id": call_id}],
        }

    builder = StateGraph(UnderwritingState)
    builder.add_node("plan_node", plan_node)
    builder.add_node("execute_node", execute_node)
    builder.add_node("analyze_node", analyze_node)
    builder.add_node("skeptic_challenge_node", skeptic_challenge_node)
    builder.add_node(
        "coverage_gap_and_z3_finalize_gate_node", coverage_gap_and_z3_finalize_gate_node
    )
    builder.add_node("human_consent_node", human_consent_node)
    builder.add_node("commit_disbursement_node", commit_disbursement_node)
    builder.add_node("reject_consent_node", reject_consent_node)

    builder.add_edge(START, "plan_node")
    builder.add_edge("plan_node", "execute_node")
    builder.add_edge("execute_node", "analyze_node")
    builder.add_edge("analyze_node", "skeptic_challenge_node")
    builder.add_edge("skeptic_challenge_node", "coverage_gap_and_z3_finalize_gate_node")
    builder.add_edge("commit_disbursement_node", END)
    builder.add_edge("reject_consent_node", END)

    return builder.compile(checkpointer=active_checkpointer)


class UnderwritingRunner:
    """Ergonomic thread-safe runtime runner wrapping compiled 5-phase LangGraph workflow."""

    def __init__(
        self,
        *,
        repo: REALedgerRepository | None = None,
        repo_root: Path | None = None,
        ontology_lookup: OntologyLookup | None = None,
        allow_eval_score_override: bool = False,
        investigator_model: str | None = None,
        skeptic_model: str | None = None,
    ) -> None:
        self.repo: REALedgerRepository = repo or InMemoryREALedgerRepository()
        self.repo_root = (repo_root or Path.cwd()).resolve()
        self.investigator_model = investigator_model
        self.skeptic_model = skeptic_model
        self.checkpointer = InMemorySaver()
        self._apps_guard = threading.Lock()
        self._app_locks: dict[str, threading.Lock] = {}
        self._known_apps: set[str] = set()
        self._completed_consent: set[str] = set()
        self.graph = build_underwriting_graph(
            repo=self.repo,
            repo_root=self.repo_root,
            checkpointer=self.checkpointer,
            ontology_lookup=ontology_lookup,
            allow_eval_score_override=allow_eval_score_override,
        )

    def _get_app_lock(self, application_id: str) -> threading.Lock:
        with self._apps_guard:
            lock = self._app_locks.get(application_id)
            if lock is None:
                lock = threading.Lock()
                self._app_locks[application_id] = lock
            return lock

    def _register_application_id(self, application_id: str) -> None:
        with self._apps_guard:
            if application_id in self._known_apps:
                raise ValueError(f"Duplicate application_id: {application_id}")
            self._known_apps.add(application_id)

    def _initial_state(
        self,
        payload: dict[str, Any],
        *,
        parent_verified_application_id: str | None = None,
    ) -> UnderwritingState:
        app_id = str(payload.get("application_id") or f"app_{uuid4().hex[:12]}")
        self._register_application_id(app_id)
        cfg = ModelRoutingConfig.from_env()
        inv_model = str(
            payload.get("investigator_model") or self.investigator_model or cfg.investigator_model
        )
        sk_model = str(payload.get("skeptic_model") or self.skeptic_model or cfg.skeptic_model)
        assert_distinct_models(inv_model, sk_model)
        return {
            "application_id": app_id,
            "agent_id": str(payload.get("agent_id") or f"agent_{uuid4().hex[:8]}"),
            "country_iso3": str(payload.get("country_iso3") or "NGA"),
            "industry_isic": str(payload.get("industry_isic") or "C10_AGRO_COLDCHAIN"),
            "loan_tier": payload.get("loan_tier", "micro"),
            "submitted_artifacts": list(payload.get("submitted_artifacts") or []),
            "missing_artifacts": [],
            "investigator_model": inv_model,
            "skeptic_model": sk_model,
            "document_bytes_b64": payload.get("document_bytes_b64"),
            "document_phash": payload.get("document_phash") or payload.get("proof_phash"),
            "ocr_text": str(payload.get("ocr_text") or ""),
            "selected_switch_ids": [str(s) for s in list(payload.get("selected_switch_ids") or [])],
            "parent_verified_application_id": parent_verified_application_id,
            "raw_application": dict(payload),
            "evidence_call_ids": [],
            "phase_trace": [],
        }

    @trace_underwriting_step(name="verigreen_underwrite_start", run_type="chain")
    def start(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute phases 1-5 until END or HITL interrupt()."""
        state = self._initial_state(payload)
        app_id = state["application_id"]
        config = {"configurable": {"thread_id": app_id}}
        with self._get_app_lock(app_id):
            result = dict(self.graph.invoke(state, config=config))
        if "__interrupt__" in result:
            result["interrupt_payload"] = [item.value for item in result["__interrupt__"]]
            result["final_decision"] = "AWAITING_CONSENT"
        else:
            result["interrupt_payload"] = []
        return result

    @trace_underwriting_step(name="verigreen_underwrite_consent", run_type="chain")
    def resume_consent(
        self,
        application_id: str,
        *,
        approved: bool,
        selected_switch_ids: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Resume a paused interrupt() application with atomic per-application locking."""
        with self._get_app_lock(application_id):
            config = {"configurable": {"thread_id": application_id}}
            snapshot = self.graph.get_state(config)
            if not snapshot.values:
                raise KeyError(f"Unknown underwriting application_id: {application_id}")
            if application_id in self._completed_consent or not snapshot.interrupts:
                raise ValueError(f"Application {application_id} is not awaiting human consent.")

            resume_payload: dict[str, Any] = {"approved": approved}
            if selected_switch_ids is not None:
                # Validate switches BEFORE resuming interrupt() so invalid 400s never brick consent.
                industry = str(snapshot.values.get("industry_isic") or "C10_AGRO_COLDCHAIN")
                raw_app = dict(snapshot.values.get("raw_application") or {})
                validated = apply_green_switches(
                    industry_isic=industry,
                    switch_ids=[str(s) for s in selected_switch_ids],
                    claimed_solar_share_pct=_finite(raw_app.get("claimed_solar_share_pct"), 0.0),
                    energy_spend_usd=_finite(raw_app.get("energy_spend_usd"), 150.0),
                    diesel_receipts_usd=_finite(raw_app.get("diesel_receipts_usd"), 0.0),
                )
                resume_payload["selected_switch_ids"] = list(validated.selected_switch_ids)

            result = dict(self.graph.invoke(Command(resume=resume_payload), config=config))
            self._completed_consent.add(application_id)
            result["interrupt_payload"] = []
            return result

    @trace_underwriting_step(name="verigreen_underwrite_reapply_switches", run_type="chain")
    def reapply_with_switches(
        self,
        parent_application_id: str,
        *,
        selected_switch_ids: Sequence[str],
    ) -> dict[str, Any]:
        """Re-verify a Skeptic-approved UNSAT application using committed Green Switches."""
        with self._get_app_lock(parent_application_id):
            parent_config = {"configurable": {"thread_id": parent_application_id}}
            snapshot = self.graph.get_state(parent_config)
            if not snapshot.values:
                raise KeyError(f"Unknown underwriting application_id: {parent_application_id}")
            if snapshot.values.get("skeptic_verdict") != "SURVIVED" or bool(
                snapshot.values.get("missing_artifacts")
            ):
                raise PermissionError(
                    "Green Switches cannot override a refuted or incomplete document proof."
                )
            if (
                parent_application_id in self._completed_consent
                or snapshot.values.get("final_decision") != "REJECTED"
            ):
                raise ValueError(
                    f"Application {parent_application_id} is not eligible for switch re-verification."
                )
            industry = str(snapshot.values.get("industry_isic") or "C10_AGRO_COLDCHAIN")
            parent_raw = dict(snapshot.values.get("raw_application") or {})
            validated = apply_green_switches(
                industry_isic=industry,
                switch_ids=[str(s) for s in selected_switch_ids],
                claimed_solar_share_pct=_finite(parent_raw.get("claimed_solar_share_pct"), 0.0),
                energy_spend_usd=_finite(parent_raw.get("energy_spend_usd"), 150.0),
                diesel_receipts_usd=_finite(parent_raw.get("diesel_receipts_usd"), 0.0),
            )
            child_payload = dict(parent_raw)
            child_payload.pop("application_id", None)
            child_payload["selected_switch_ids"] = list(validated.selected_switch_ids)

        child_state = self._initial_state(
            child_payload, parent_verified_application_id=parent_application_id
        )
        child_app_id = child_state["application_id"]
        child_config = {"configurable": {"thread_id": child_app_id}}
        with self._get_app_lock(child_app_id):
            result = dict(self.graph.invoke(child_state, config=child_config))
        if "__interrupt__" in result:
            result["interrupt_payload"] = [item.value for item in result["__interrupt__"]]
            result["final_decision"] = "AWAITING_CONSENT"
        else:
            result["interrupt_payload"] = []
        return result

    async def astream_phases(self, payload: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        """Stream node-by-node LangGraph updates without blocking the asyncio event loop."""
        state = self._initial_state(payload)
        app_id = state["application_id"]
        config = {"configurable": {"thread_id": app_id}}
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

        def _worker() -> None:
            try:
                with self._get_app_lock(app_id):
                    for update in self.graph.stream(state, config=config, stream_mode="updates"):
                        for node_name, node_delta in update.items():
                            if node_name == "__interrupt__" and isinstance(
                                node_delta, (list, tuple)
                            ):
                                serializable = {
                                    "interrupts": [
                                        getattr(item, "value", item) for item in node_delta
                                    ]
                                }
                            else:
                                serializable = (
                                    node_delta
                                    if isinstance(node_delta, dict)
                                    else {"value": node_delta}
                                )
                            loop.call_soon_threadsafe(
                                queue.put_nowait,
                                {
                                    "event": "phase_update",
                                    "node": node_name,
                                    "application_id": app_id,
                                    "data": serializable,
                                },
                            )
                    snapshot = self.graph.get_state(config)
                    final_values = dict(snapshot.values)
                    if snapshot.interrupts:
                        final_values["final_decision"] = "AWAITING_CONSENT"
                        final_values["interrupt_payload"] = [
                            item.value for item in snapshot.interrupts
                        ]
                    else:
                        final_values["interrupt_payload"] = []
                    loop.call_soon_threadsafe(
                        queue.put_nowait,
                        {
                            "event": "workflow_complete",
                            "application_id": app_id,
                            "data": final_values,
                        },
                    )
            except Exception as exc:
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {
                        "event": "error",
                        "application_id": app_id,
                        "detail": str(exc),
                    },
                )
            finally:
                loop.call_soon_threadsafe(queue.put_nowait, None)

        task = asyncio.create_task(asyncio.to_thread(_worker))
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item
        await task
