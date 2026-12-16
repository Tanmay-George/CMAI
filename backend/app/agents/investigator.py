"""Evidence-grounded AI Investigation Agent with strict LLM fallback.

Design guarantees (from CampusMind AI spec):
  1. Receives ONLY verified structured records from the backend.
  2. Strictly separates Observed Facts from Hypotheses / Possible Causes.
  3. Never states an unverified equipment fault as confirmed fact.
  4. If the external LLM API key is missing, disabled (LLM_DISABLED=1), times out,
     or returns invalid JSON, deterministically falls back to rule-engine-v1 so
     investigation, recommendations, and ticketing NEVER break.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from ..config import get_settings

logger = logging.getLogger("campusmind.agent")


DISCLAIMER = (
    "Possible causes listed below are evidence-based hypotheses generated from meter deviations "
    "and building schedules. They are NOT confirmed equipment faults until verified by a technician."
)


def _build_observed_facts(context: dict[str, Any]) -> list[dict[str, Any]]:
    """Construct verified, immutable factual evidence items."""
    direction = "above" if context["deviation_kwh"] >= 0 else "below"
    facts = [
        {
            "metric": "Observed Consumption",
            "value": f"{context['actual_kwh']:.1f} kWh",
            "detail": f"Recorded in {context['building_name']} at {context['timestamp']}",
            "source": "meter_reading",
        },
        {
            "metric": "Expected Contextual Baseline",
            "value": f"{context['expected_kwh']:.1f} kWh",
            "detail": f"Comparable schedule state: {context['schedule_state'].replace('_', ' ')}",
            "source": "ml_baseline",
        },
        {
            "metric": "Deviation",
            "value": f"{context['deviation_kwh']:+.1f} kWh ({context['deviation_percentage']:+.1f}%)",
            "detail": f"Statistical z-score = {context['z_score']:+.2f} ({direction} expected norm)",
            "source": "contextual_detector",
        },
        {
            "metric": "Building Context",
            "value": context["building_type"].title(),
            "detail": f"{context['chiller_zone']} · Capacity {context['capacity_people']} people",
            "source": "building_registry",
        },
    ]
    if context.get("prior_3h_avg_kwh") is not None:
        facts.append(
            {
                "metric": "Prior 3-Hour Avg",
                "value": f"{context['prior_3h_avg_kwh']:.1f} kWh",
                "detail": "Preceding readings before the flagged timestamp",
                "source": "energy_readings",
            }
        )
    if context.get("occupancy_est") is not None:
        facts.append(
            {
                "metric": "Estimated Occupancy",
                "value": f"{context['occupancy_est']} people",
                "detail": "Simulated/synthetic occupancy context for demo",
                "source": "synthetic_context",
            }
        )
    if context.get("temperature_c") is not None:
        facts.append(
            {
                "metric": "Ambient Temperature",
                "value": f"{context['temperature_c']:.1f} °C",
                "detail": "Outdoor reference temperature at reading timestamp",
                "source": "synthetic_weather",
            }
        )
    return facts


def _deterministic_investigation(context: dict[str, Any], reason: str | None = None) -> dict[str, Any]:
    """Rich evidence-grounded deterministic fallback investigation."""
    a_type = context["anomaly_type"]
    bname = context["building_name"]
    dev_pct = context["deviation_percentage"]
    actual = context["actual_kwh"]
    expected = context["expected_kwh"]
    chiller = context["chiller_zone"]
    severity = context["severity"]

    if a_type == "after_hours_usage":
        summary = (
            f"{bname} recorded {actual:.1f} kWh against an expected after-hours baseline of "
            f"{expected:.1f} kWh ({dev_pct:+.1f}%). Because this occurred outside normal scheduled hours, "
            f"unscheduled HVAC, lighting, or compute loads should be inspected first."
        )
        causes = [
            {
                "hypothesis": "HVAC / AHU setback schedule failed to engage",
                "likelihood": "High",
                "rationale": f"After-hours load delta ({context['deviation_kwh']:+.1f} kWh) is consistent with active cooling loop ({chiller}).",
            },
            {
                "hypothesis": "Lab servers, workstations, or lighting zones left powered on",
                "likelihood": "Medium-High",
                "rationale": "Computing and academic spaces frequently retain active plug loads when evening shutdown checklists are missed.",
            },
            {
                "hypothesis": "Unscheduled late-evening student event or maintenance test",
                "likelihood": "Medium",
                "rationale": "Verify room-booking logs and access card activity before attributing to equipment fault.",
            },
        ]
        checks = [
            {"step": 1, "action": f"Inspect BMS schedule & setpoint logs for {chiller}.", "owner": "HVAC Technician", "eta_min": 15},
            {"step": 2, "action": f"Check evening badge/access logs and active lab floor lighting in {bname}.", "owner": "Campus Security", "eta_min": 10},
            {"step": 3, "action": "Audit server rack & workstation power draw on distribution panel B.", "owner": "Electrical Ops", "eta_min": 20},
            {"step": 4, "action": "Compare next 24h post-inspection readings against baseline to confirm normalization.", "owner": "Energy Analyst", "eta_min": 10},
        ]
        confidence = "high" if abs(context["z_score"]) >= 4.0 else "medium"

    elif a_type == "weekend_equipment_run":
        summary = (
            f"{bname} drew {actual:.1f} kWh on a weekend when the expected baseline is {expected:.1f} kWh "
            f"({dev_pct:+.1f}%). This suggests heavy lab machinery or environmental systems operated during a closed window."
        )
        causes = [
            {
                "hypothesis": "Heavy workshop/laboratory equipment left running or unscheduled experiment",
                "likelihood": "High",
                "rationale": "Spike magnitude aligns with typical daytime equipment loads in this building type.",
            },
            {
                "hypothesis": "Weekend BMS override left in manual 'Occupied' mode",
                "likelihood": "Medium-High",
                "rationale": f"Check manual overrides on {chiller} controllers.",
            },
            {
                "hypothesis": "Sub-meter telemetry duplicate or calibration drift",
                "likelihood": "Low-Medium",
                "rationale": "Confirm against raw utility panel meter reading.",
            },
        ]
        checks = [
            {"step": 1, "action": f"Verify weekend lab booking approvals for {bname}.", "owner": "Lab Manager", "eta_min": 10},
            {"step": 2, "action": f"Review {chiller} override status and reset to weekend setback if unauthorized.", "owner": "HVAC Technician", "eta_min": 15},
            {"step": 3, "action": "Inspect circuit breaker logs for equipment shutdown times.", "owner": "Electrical Ops", "eta_min": 20},
        ]
        confidence = "medium"

    elif a_type == "occupancy_hvac_surge":
        summary = (
            f"{bname} reached {actual:.1f} kWh vs {expected:.1f} kWh expected ({dev_pct:+.1f}%) during occupied hours. "
            f"Elevated foot traffic, solar heat gain, or cooling plant inefficiency may be driving the extra demand."
        )
        causes = [
            {
                "hypothesis": "Higher-than-normal occupancy increasing ventilation & cooling load",
                "likelihood": "High",
                "rationale": f"Observed occupancy/peak timing matches high-traffic demand inside {bname}.",
            },
            {
                "hypothesis": "Chiller COP degradation, clogged filters, or stuck economizer damper",
                "likelihood": "Medium-High",
                "rationale": f"{chiller} may be working harder to hold setpoint temperature.",
            },
            {
                "hypothesis": "Simultaneous start-up of high-draw auxiliary equipment",
                "likelihood": "Low-Medium",
                "rationale": "Check demand-limit staging across adjacent zones.",
            },
        ]
        checks = [
            {"step": 1, "action": f"Measure supply/return air delta-T and filter pressure drop on {chiller}.", "owner": "HVAC Technician", "eta_min": 20},
            {"step": 2, "action": "Cross-check occupancy counters / Wi-Fi client density for reading hall or zone surge.", "owner": "Facilities Ops", "eta_min": 10},
            {"step": 3, "action": "Apply temporary 1 °C deadband eco-setpoint if comfort thresholds permit.", "owner": "Energy Analyst", "eta_min": 10},
        ]
        confidence = "medium"

    else:
        summary = (
            f"{bname} deviated by {dev_pct:+.1f}% ({actual:.1f} kWh observed vs {expected:.1f} kWh expected, "
            f"z={context['z_score']:+.2f}). Structured field checks are recommended before confirming any fault."
        )
        causes = [
            {
                "hypothesis": "Equipment cycling anomaly or HVAC control drift",
                "likelihood": "Medium-High",
                "rationale": "Sustained offset from contextual hourly baseline warrants controller inspection.",
            },
            {
                "hypothesis": "Unusual occupancy schedule or temporary load transfer",
                "likelihood": "Medium",
                "rationale": "Cross-reference campus event schedule and maintenance logs.",
            },
            {
                "hypothesis": "Meter reading glitch or sensor drift",
                "likelihood": "Low-Medium",
                "rationale": "Verify raw sub-meter pulse counter against BMS feed.",
            },
        ]
        checks = [
            {"step": 1, "action": f"Inspect panel load log for {bname} around {context['timestamp']}.", "owner": "Electrical Ops", "eta_min": 15},
            {"step": 2, "action": f"Check {chiller} alarm history and runtime hours.", "owner": "HVAC Technician", "eta_min": 15},
            {"step": 3, "action": "Re-evaluate next 6 hourly readings to see if spike persists.", "owner": "Energy Analyst", "eta_min": 10},
        ]
        confidence = "medium"

    priority = "critical" if severity == "critical" else ("high" if severity == "high" else "medium")

    return {
        "summary": summary,
        "observed_facts": _build_observed_facts(context),
        "possible_causes": causes,
        "recommended_checks": checks,
        "priority": priority,
        "confidence": confidence,
        "engine_mode": "deterministic_fallback",
        "model_used": "rule-engine-v1",
        "disclaimer": DISCLAIMER,
        "fallback_reason": reason,
    }


def _call_llm_json(context: dict[str, Any]) -> dict[str, Any]:
    """Call OpenAI-compatible chat completions endpoint with strict JSON prompt."""
    settings = get_settings()
    endpoint = settings.llm_base_url.rstrip("/") + "/chat/completions"

    system_prompt = (
        "You are CampusMind AI, a careful university energy-operations investigation agent. "
        "ONLY use the verified numeric fields supplied by the user. Never invent live sensor facts "
        "or claim an equipment fault is confirmed. Always label causes as hypotheses requiring human check. "
        "Respond with valid JSON ONLY matching keys: summary (string), possible_causes (list of "
        "{hypothesis, likelihood, rationale}), recommended_checks (list of {step, action, owner, eta_min}), "
        "priority ('low'|'medium'|'high'|'critical'), confidence ('low'|'medium'|'high')."
    )
    user_payload = json.dumps(
        {
            "building_name": context["building_name"],
            "building_type": context["building_type"],
            "chiller_zone": context["chiller_zone"],
            "timestamp": context["timestamp"],
            "anomaly_type": context["anomaly_type"],
            "schedule_state": context["schedule_state"],
            "actual_kwh": context["actual_kwh"],
            "expected_kwh": context["expected_kwh"],
            "deviation_kwh": context["deviation_kwh"],
            "deviation_percentage": context["deviation_percentage"],
            "z_score": context["z_score"],
            "severity": context["severity"],
            "temperature_c": context.get("temperature_c"),
            "occupancy_est": context.get("occupancy_est"),
            "prior_3h_avg_kwh": context.get("prior_3h_avg_kwh"),
        }
    )

    headers = {
        "Authorization": f"Bearer {settings.effective_llm_api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": settings.llm_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Investigate this verified anomaly record:\n{user_payload}"},
        ],
    }

    with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
        resp = client.post(endpoint, headers=headers, json=body)
        resp.raise_for_status()
        data = resp.json()
        raw_content = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw_content)

    # Validate minimum required shape before trusting
    if not isinstance(parsed.get("summary"), str) or not isinstance(parsed.get("possible_causes"), list):
        raise ValueError("LLM JSON response missing required keys")

    return {
        "summary": parsed["summary"].strip(),
        "observed_facts": _build_observed_facts(context),  # ALWAYS server-derived for zero hallucination!
        "possible_causes": parsed["possible_causes"][:5],
        "recommended_checks": parsed.get("recommended_checks", [])[:6],
        "priority": parsed.get("priority", context["severity"]) if parsed.get("priority") in {"low", "medium", "high", "critical"} else "high",
        "confidence": parsed.get("confidence", "medium") if parsed.get("confidence") in {"low", "medium", "high"} else "medium",
        "engine_mode": "llm",
        "model_used": settings.llm_model,
        "disclaimer": DISCLAIMER,
        "fallback_reason": None,
    }


def investigate_anomaly(context: dict[str, Any], force_fallback: bool = False) -> dict[str, Any]:
    """Run structured anomaly investigation with automatic fallback & latency timing."""
    settings = get_settings()
    t0 = time.perf_counter()

    if force_fallback:
        res = _deterministic_investigation(context, reason="Fallback explicitly requested for drill/verification.")
    elif settings.llm_disabled:
        res = _deterministic_investigation(context, reason="LLM_DISABLED=true (chaos drill / forced safe fallback).")
    elif not settings.effective_llm_api_key:
        res = _deterministic_investigation(
            context,
            reason="No LLM_API_KEY / OPENAI_API_KEY configured — using deterministic evidence-grounded engine.",
        )
    else:
        try:
            res = _call_llm_json(context)
        except Exception as exc:
            logger.warning("LLM investigation failed; switching to deterministic fallback: %s", exc)
            res = _deterministic_investigation(context, reason=f"LLM call error: {type(exc).__name__} — safe fallback engaged.")

    res["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return res
