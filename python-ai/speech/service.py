"""Speech recognition service using faster-whisper when installed & model weights available.
Never fabricates transcripts. Preserves original audio and flags uncertain segments.
"""
from __future__ import annotations

import os
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

from audio_quality.analyzer import analyze_audio_quality


def _load_wav_float32_16k(path: Path) -> np.ndarray | None:
    """Loads PCM WAV using stdlib wave + numpy (avoids PyAV metadata_errors incompatibility on Python 3.14)."""
    if path.suffix.lower() != ".wav":
        return None
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sw == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        return None
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    if sr != 16000 and len(data) > 0:
        n_out = max(1, int(round(len(data) * 16000.0 / sr)))
        data = np.interp(np.linspace(0, len(data) - 1, n_out), np.arange(len(data)), data).astype(np.float32)
    return data

_SUPPORTED_HINTS = {
    "en": "English",
    "hi": "Hindi",
    "or": "Odia (limited local ASR accuracy; verify transcript manually)",
    "hi-en": "Hindi-English Code-Mixed",
    "or-en": "Odia-English Code-Mixed (manual confirmation recommended)",
}


def transcribe_audio(
    file_path: str | Path,
    language_hint: str = "auto",
    task: str = "transcribe",
    allow_download: bool = False,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    quality = analyze_audio_quality(file_path)

    if not quality.get("usable", False):
        return {
            "status": "uncertain_audio",
            "model_used": "none (blocked by audio quality gate)",
            "language_hint": language_hint,
            "language_detected": None,
            "transcript": "",
            "segments": [],
            "confidence_label": "Unavailable",
            "requires_human_confirmation": True,
            "message": "Audio quality check flagged this recording as unusable or near-silent. No transcript was fabricated. Please re-record or enter a confirmed manual transcript.",
            "audio_quality": quality,
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }

    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as exc:
        return {
            "status": "engine_unavailable",
            "model_used": "faster-whisper (not importable)",
            "language_hint": language_hint,
            "language_detected": None,
            "transcript": "",
            "segments": [],
            "confidence_label": "Unavailable",
            "requires_human_confirmation": True,
            "message": f"Local ASR library unavailable ({exc}). Original audio preserved for manual review.",
            "audio_quality": quality,
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }

    model_size = os.getenv("WHISPER_MODEL", "tiny")
    # Default allows using cached/local HuggingFace snapshot cleanly
    local_only = os.getenv("WHISPER_LOCAL_ONLY", "false").lower() == "true"

    # Pass any of the 11 supported Indian language codes explicitly to Whisper
    _WHISPER_LANG_CODES = {"en", "hi", "bn", "ta", "te", "mr", "gu", "kn", "ml", "pa", "or"}
    norm_hint = (language_hint or "auto").strip().lower().split("-")[0]
    whisper_lang = norm_hint if norm_hint in _WHISPER_LANG_CODES else None

    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8", local_files_only=local_only)
        audio_input: Any = _load_wav_float32_16k(Path(file_path))
        if audio_input is None:
            audio_input = str(file_path)
        eff_task = "translate" if task == "translate" else "transcribe"
        segments_gen, info = model.transcribe(
            audio_input,
            language=whisper_lang,
            task=eff_task,
            beam_size=1,
            vad_filter=True,
        )
        segments = []
        full_text_parts = []
        low_conf_count = 0
        for seg in segments_gen:
            # avg_logprob closer to 0 means higher confidence; < -0.7 is uncertain
            avg_lp = float(getattr(seg, "avg_logprob", -1.0))
            uncertain = avg_lp < -0.75 or float(getattr(seg, "no_speech_prob", 0.0)) > 0.6
            if uncertain:
                low_conf_count += 1
            text = seg.text.strip()
            full_text_parts.append(text)
            segments.append({
                "start": round(float(seg.start), 2),
                "end": round(float(seg.end), 2),
                "text": text,
                "avg_logprob": round(avg_lp, 3),
                "uncertain": uncertain,
            })

        transcript = " ".join(full_text_parts).strip()
        if not transcript:
            conf_label = "Unavailable"
        elif low_conf_count > 0 or quality.get("quality_status") == "quality_warning":
            conf_label = "Low"
        else:
            conf_label = "Medium"

        return {
            "status": "transcribed" if transcript else "no_speech_detected",
            "model_used": f"faster-whisper/{model_size} (int8, cpu)",
            "language_hint": language_hint,
            "language_detected": getattr(info, "language", None),
            "language_probability": round(float(getattr(info, "language_probability", 0.0)), 3),
            "transcript": transcript,
            "segments": segments,
            "uncertain_segment_count": low_conf_count,
            "confidence_label": conf_label,
            "requires_human_confirmation": True,
            "message": "Verify code-mixed / medical terminology against the original audio recording before marking confirmed.",
            "audio_quality": quality,
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }
    except Exception as exc:
        return {
            "status": "model_weights_missing",
            "model_used": f"faster-whisper/{model_size}",
            "language_hint": language_hint,
            "language_detected": None,
            "transcript": "",
            "segments": [],
            "confidence_label": "Unavailable",
            "requires_human_confirmation": True,
            "message": (
                f"Local Whisper '{model_size}' weights are not cached locally (set WHISPER_AUTO_DOWNLOAD=true to download). "
                f"Original audio and real signal-quality metrics are preserved. Details: {exc}"
            ),
            "supported_language_hints": _SUPPORTED_HINTS,
            "audio_quality": quality,
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }
