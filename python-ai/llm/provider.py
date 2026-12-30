"""Interchangeable LLM Provider architecture for SWARAYA.
Supports:
  1. Local Ollama (default free/private option: http://127.0.0.1:11434)
  2. Optional OpenAI-compatible cloud/local endpoint (explicit env opt-in only)
  3. Graceful grounded extractive fallback (never fabricates medical/clinical advice)
"""
from __future__ import annotations

import json
import os
import time
from typing import Any

import requests

SYSTEM_SAFETY_PROMPT = (
    "You are SWARAYA, an evidence-first workflow assistant for frontline workers "
    "(Healthcare/Nursing, Veterinary, and Plant/Agriculture). "
    "RULES: Only state facts supported by the provided task evidence or approved SOP passages. "
    "Cite source filenames explicitly. If information is missing or conflicting, state that clearly. "
    "NEVER diagnose, prescribe, continue/stop medication, or certify structural/electrical/medical safety. "
    "Respond concisely in the user's language (English or Hindi)."
)


class LLMProviderStatus:
    @staticmethod
    def probe() -> dict[str, Any]:
        ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        ollama_model = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
        cloud_url = os.getenv("LLM_API_URL", "").strip()
        cloud_key = os.getenv("LLM_API_KEY", "").strip()
        cloud_model = os.getenv("LLM_MODEL", "").strip()

        # 1. Check local Ollama first (privacy-preserving)
        try:
            r = requests.get(f"{ollama_url}/api/tags", timeout=1.5)
            if r.status_code == 200:
                models = [m.get("name", "") for m in r.json().get("models", [])]
                return {
                    "connected": True,
                    "provider": "ollama_local",
                    "model": ollama_model if ollama_model in models else (models[0] if models else ollama_model),
                    "available_models": models,
                    "privacy_mode": "local_on_device",
                }
        except Exception:
            pass

        # 2. Check optional OpenAI-compatible endpoint (only if explicitly configured)
        if cloud_url and cloud_key and cloud_model:
            return {
                "connected": True,
                "provider": "openai_compatible_configured",
                "model": cloud_model,
                "available_models": [cloud_model],
                "privacy_mode": "external_opt_in",
            }

        return {
            "connected": False,
            "provider": "grounded_extractive_fallback",
            "model": None,
            "available_models": [],
            "privacy_mode": "local_on_device",
            "note": "No local Ollama server running on :11434 and no external LLM API configured. Using deterministic grounded fallback.",
        }


def generate_grounded_response(
    prompt: str,
    context_passages: list[dict[str, Any]] | None = None,
    conversation_history: list[dict[str, str]] | None = None,
    expect_json: bool = False,
    timeout_sec: float = 25.0,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    status = LLMProviderStatus.probe()

    ctx_block = ""
    if context_passages:
        parts = []
        for idx, p in enumerate(context_passages[:5], start=1):
            src = p.get("source_file", f"source_{idx}")
            parts.append(f"[{idx}] ({src}): {p.get('excerpt', p.get('text', ''))}")
        ctx_block = "\n\nApproved Context:\n" + "\n".join(parts)

    full_prompt = prompt + ctx_block

    # Path 1: Local Ollama
    if status["provider"] == "ollama_local":
        ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        model = status["model"]
        messages = [{"role": "system", "content": SYSTEM_SAFETY_PROMPT}]
        for h in (conversation_history or [])[-6:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": str(h["content"])})
        messages.append({"role": "user", "content": full_prompt})
        payload: dict[str, Any] = {"model": model, "messages": messages, "stream": False}
        if expect_json:
            payload["format"] = "json"
        try:
            r = requests.post(f"{ollama_url}/api/chat", json=payload, timeout=timeout_sec)
            if r.status_code == 200:
                text = (r.json().get("message", {}).get("content") or "").strip()
                parsed_json = None
                if expect_json:
                    try:
                        parsed_json = json.loads(text)
                    except json.JSONDecodeError:
                        parsed_json = None
                return {
                    "ok": True,
                    "is_llm": True,
                    "provider": "ollama_local",
                    "model": model,
                    "text": text,
                    "json": parsed_json,
                    "duration_ms": int((time.perf_counter() - t0) * 1000),
                }
        except Exception as exc:
            return _fallback_response(prompt, context_passages, t0, error=f"Ollama call failed: {exc}")

    # Path 2: Optional OpenAI-compatible endpoint
    if status["provider"] == "openai_compatible_configured":
        url = os.getenv("LLM_API_URL", "").rstrip("/")
        key = os.getenv("LLM_API_KEY", "").strip()
        model = os.getenv("LLM_MODEL", "").strip()
        messages = [{"role": "system", "content": SYSTEM_SAFETY_PROMPT}]
        for h in (conversation_history or [])[-6:]:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": str(h["content"])})
        messages.append({"role": "user", "content": full_prompt})
        try:
            r = requests.post(
                f"{url}/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.1},
                timeout=timeout_sec,
            )
            if r.status_code == 200:
                text = r.json()["choices"][0]["message"]["content"].strip()
                return {
                    "ok": True,
                    "is_llm": True,
                    "provider": "openai_compatible",
                    "model": model,
                    "text": text,
                    "json": None,
                    "duration_ms": int((time.perf_counter() - t0) * 1000),
                }
        except Exception as exc:
            return _fallback_response(prompt, context_passages, t0, error=f"External LLM call failed: {exc}")

    # Path 3: Honest deterministic grounded fallback
    return _fallback_response(prompt, context_passages, t0)


def _fallback_response(
    prompt: str,
    context_passages: list[dict[str, Any]] | None,
    t0: float,
    error: str | None = None,
) -> dict[str, Any]:
    if context_passages:
        top = context_passages[0]
        src = top.get("source_file", "approved_sop")
        excerpt = top.get("excerpt", top.get("text", "")).strip()
        text = f"Grounded excerpt from {src}: {excerpt}"
    else:
        text = (
            "No local/cloud LLM is currently active, and no matching approved SOP passage was retrieved. "
            "Install and start Ollama (e.g., `ollama run llama3.2:3b`) for generative reasoning; "
            "deterministic rules, OCR, ASR, and validation remain fully operational."
        )
    return {
        "ok": True,
        "is_llm": False,
        "provider": "grounded_extractive_fallback",
        "model": None,
        "text": text,
        "json": None,
        "fallback_error": error,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
