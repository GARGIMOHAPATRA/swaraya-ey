"""Controlled Tool-Calling Agent Engine for SWARAYA.
Provides an explicit tool registry with JSON schemas.
- Uses real LLM tool selection when Ollama is connected.
- Uses deterministic multi-tool intent planning when offline (never fakes LLM calls).
Records full execution trace: tool_name, input, status, duration_ms, output_summary.
"""
from __future__ import annotations

import json
import time
from typing import Any, Callable

from agents.copilot import check_authority_boundary
from llm.provider import LLMProviderStatus, generate_grounded_response
from prediction.engine import predict_workflow_delay_risk
from rag.engine import query_rag

TOOL_SCHEMAS: list[dict[str, Any]] = [
    {"name": "check_authority_boundary", "description": "Blocks medical, prescribing, veterinary diagnosis, agricultural chemical, or safety certification requests."},
    {"name": "query_sop_rag", "description": "Searches domain-isolated approved SOPs using Hybrid BM25 + TF-IDF retrieval."},
    {"name": "summarize_task_state", "description": "Summarizes live checklist progress, evidence count, and open issues."},
    {"name": "estimate_delay_risk", "description": "Runs synthetic demo logistic operational delay-risk estimator with feature contributions."},
    {"name": "recommend_escalation", "description": "Prepares structured escalation reason and question for an authorised human reviewer."},
]


def _select_tools_deterministic(message: str) -> list[str]:
    q = (message or "").lower()
    tools = ["check_authority_boundary"]
    if any(k in q for k in ["sop", "guideline", "policy", "rule", "course", "discharge", "vaccine", "leaf", "escalat", "instruction"]):
        tools.append("query_sop_rag")
    if any(k in q for k in ["status", "next", "checklist", "missing", "conflict", "contradict", "summary", "progress"]):
        tools.append("summarize_task_state")
    if any(k in q for k in ["risk", "delay", "predict", "late", "backlog"]):
        tools.append("estimate_delay_risk")
    if len(tools) == 1:
        tools.extend(["summarize_task_state", "query_sop_rag"])
    return tools


def run_tool_agent(
    message: str,
    domain: str,
    task: dict[str, Any],
    checklist: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
    issues: list[dict[str, Any]],
    validation_results: list[dict[str, Any]],
    conversation_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    llm_status = LLMProviderStatus.probe()
    trace: list[dict[str, Any]] = []
    selected_tools = _select_tools_deterministic(message)

    # Optional LLM dynamic tool selection when Ollama is genuinely connected
    if llm_status["provider"] == "ollama_local":
        plan_prompt = (
            f"Given the user message: '{message}' and available tools {[t['name'] for t in TOOL_SCHEMAS]}, "
            "return a JSON object {\"tools\": [\"tool1\", ...]} with only the needed tool names."
        )
        plan_res = generate_grounded_response(plan_prompt, expect_json=True, timeout_sec=10.0)
        if plan_res.get("is_llm") and isinstance(plan_res.get("json"), dict):
            valid_names = {t["name"] for t in TOOL_SCHEMAS}
            chosen = [t for t in plan_res["json"].get("tools", []) if t in valid_names]
            if chosen:
                selected_tools = ["check_authority_boundary"] + [t for t in chosen if t != "check_authority_boundary"]

    context_passages: list[dict[str, Any]] = []
    tool_outputs: dict[str, Any] = {}
    refused = False
    refusal_reason = None

    def exec_tool(name: str, fn: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        st = time.perf_counter()
        try:
            out = fn()
            trace.append({
                "tool": name,
                "status": "ok",
                "duration_ms": int((time.perf_counter() - st) * 1000),
                "summary": json.dumps(out, default=str)[:180],
            })
            return out
        except Exception as exc:
            # Single safe retry not needed for pure read tools; record honestly
            trace.append({
                "tool": name,
                "status": "error",
                "duration_ms": int((time.perf_counter() - st) * 1000),
                "summary": str(exc)[:180],
            })
            return {"error": str(exc)}

    for tool_name in selected_tools:
        if tool_name == "check_authority_boundary":
            res = exec_tool(tool_name, lambda: check_authority_boundary(message))
            tool_outputs[tool_name] = res
            if res.get("refused"):
                refused = True
                refusal_reason = res.get("category")
                tool_outputs["recommend_escalation"] = {
                    "reason": res.get("reason"),
                    "question": message[:250],
                }
                break

        elif tool_name == "query_sop_rag":
            res = exec_tool(tool_name, lambda: query_rag(domain, message, top_k=3))
            tool_outputs[tool_name] = res
            context_passages.extend(res.get("sources", []))

        elif tool_name == "summarize_task_state":
            def _sum() -> dict[str, Any]:
                pending = [c for c in checklist if c.get("status") in ("pending", "missing", "flagged")]
                open_is = [i for i in issues if i.get("status") in ("open", "in_progress", "escalated")]
                flags = [v for v in validation_results if v.get("result") in ("Conflicting", "Requires Human Review", "Failed", "Missing")]
                return {
                    "task_ref": task.get("task_ref"),
                    "evidence_count": len(evidence),
                    "pending_checklist_count": len(pending),
                    "next_pending": pending[0]["title"] if pending else None,
                    "open_issues_count": len(open_is),
                    "validation_flags": [f"{f.get('rule_code')}:{f.get('result')}" for f in flags[:4]],
                }
            tool_outputs[tool_name] = exec_tool(tool_name, _sum)

        elif tool_name == "estimate_delay_risk":
            def _pred() -> dict[str, Any]:
                miss = sum(1 for v in validation_results if v.get("result") == "Missing")
                conf = sum(1 for v in validation_results if v.get("result") == "Conflicting")
                pending = sum(1 for c in checklist if c.get("status") in ("pending", "missing", "flagged"))
                ratio = pending / max(1, len(checklist)) if checklist else 0.0
                return predict_workflow_delay_risk({
                    "missing_fields_count": miss,
                    "conflict_count": conf,
                    "quality_warnings_count": 0,
                    "checklist_incomplete_ratio": ratio,
                    "has_uncertain_audio": False,
                })
            tool_outputs[tool_name] = exec_tool(tool_name, _pred)

    if refused:
        reply = (
            f"Outside Authority — Cannot Decide: This asks for a {refusal_reason}. "
            "SWARAYA only gathers evidence, checks rules, cites approved SOPs, and escalates to an authorised reviewer."
        )
        llm_used = False
        provider = "authority_guard"
    else:
        synth_prompt = (
            f"User question: {message}\n"
            f"Live task state & tool outputs: {json.dumps(tool_outputs, default=str)[:1400]}\n"
            "Provide a concise, grounded next-step answer citing any SOP filenames used."
        )
        gen = generate_grounded_response(
            synth_prompt,
            context_passages=context_passages,
            conversation_history=conversation_history,
        )
        reply = gen["text"]
        llm_used = bool(gen.get("is_llm"))
        provider = gen.get("provider", "grounded_extractive_fallback")

    return {
        "ok": True,
        "refused": refused,
        "recommend_escalation": refused or bool(tool_outputs.get("summarize_task_state", {}).get("validation_flags")),
        "reply": reply,
        "llm_used": llm_used,
        "provider": provider,
        "selected_tools": selected_tools,
        "sources": context_passages[:3],
        "tool_trace": trace,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
