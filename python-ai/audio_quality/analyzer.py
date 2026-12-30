"""Real audio quality analyzer using Python stdlib wave + numpy.
Computes duration, empty check, RMS loudness, clipping ratio, and rough SNR estimate.
Does not claim guaranteed noise removal or transcription accuracy.
"""
from __future__ import annotations

import math
import wave
from pathlib import Path
from typing import Any

import numpy as np


def analyze_audio_quality(file_path: str | Path) -> dict[str, Any]:
    path = Path(file_path)
    if not path.exists():
        return {
            "usable": False,
            "quality_status": "missing_file",
            "warnings": ["Audio file does not exist."],
            "metrics": {},
        }

    file_size = path.stat().st_size
    if file_size == 0:
        return {
            "usable": False,
            "quality_status": "empty_audio",
            "warnings": ["Uploaded audio file is empty (0 bytes)."],
            "metrics": {"file_size_bytes": 0},
        }

    if path.suffix.lower() != ".wav":
        return {
            "usable": True,
            "quality_status": "format_uninspected",
            "warnings": [
                f"Waveform quality metrics currently inspect PCM WAV files directly; received {path.suffix.lower()}. "
                "Proceeding with ASR check if decoder is available."
            ],
            "metrics": {"file_size_bytes": file_size},
        }

    try:
        with wave.open(str(path), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            sample_rate = wf.getframerate()
            n_frames = wf.getnframes()
            raw = wf.readframes(n_frames)
    except Exception as exc:
        return {
            "usable": False,
            "quality_status": "corrupt_or_unsupported_wav",
            "warnings": [f"Could not read WAV header/frames: {exc}"],
            "metrics": {"file_size_bytes": file_size},
        }

    if sample_rate <= 0 or n_frames == 0:
        return {
            "usable": False,
            "quality_status": "empty_audio",
            "warnings": ["WAV contains 0 audio frames."],
            "metrics": {"duration_sec": 0.0, "sample_rate": sample_rate},
        }

    duration_sec = n_frames / float(sample_rate)

    if sample_width == 2:
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sample_width == 1:
        samples = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sample_width == 4:
        samples = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        return {
            "usable": True,
            "quality_status": "unusual_bit_depth",
            "warnings": [f"Unsupported PCM sample width ({sample_width} bytes) for waveform SNR check."],
            "metrics": {"duration_sec": round(duration_sec, 2), "sample_rate": sample_rate, "channels": channels},
        }

    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    rms = float(np.sqrt(np.mean(samples ** 2)))
    peak = float(np.max(np.abs(samples)))
    clipping_ratio = float(np.mean(np.abs(samples) >= 0.98))

    # Estimate noise floor from quietest 20% of 50ms windows
    win_size = max(1, int(sample_rate * 0.05))
    n_wins = len(samples) // win_size
    snr_db: float | None = None
    if n_wins >= 5:
        framed = samples[: n_wins * win_size].reshape(n_wins, win_size)
        win_rms = np.sqrt(np.mean(framed ** 2, axis=1)) + 1e-9
        noise_floor = float(np.percentile(win_rms, 20))
        signal_level = float(np.percentile(win_rms, 85))
        snr_db = round(20.0 * math.log10(signal_level / max(noise_floor, 1e-9)), 1)

    warnings: list[str] = []
    usable = True
    if duration_sec < 0.8:
        warnings.append("Audio is very short (< 0.8s); speech may be incomplete.")
    if rms < 0.008:
        warnings.append("Very low volume / near-silent recording detected. Ask worker to re-record closer to the microphone.")
        usable = False
    if clipping_ratio > 0.02:
        warnings.append(f"Audio clipping detected ({clipping_ratio * 100:.1f}% of samples). Speech words may distort.")
    if snr_db is not None and snr_db < 8.0:
        warnings.append(f"High background noise estimated (approx. SNR {snr_db} dB). Review transcript carefully.")

    if not usable:
        status = "unusable_low_signal"
    elif warnings:
        status = "quality_warning"
    else:
        status = "good"

    # Quality indicator score (0-100) — clearly labeled as audio signal quality, NOT ASR accuracy
    score = 95.0
    if rms < 0.008:
        score = 15.0
    elif rms < 0.02:
        score -= 20.0
    if snr_db is not None and snr_db < 12.0:
        score -= min(40.0, (12.0 - snr_db) * 4.0)
    if clipping_ratio > 0.01:
        score -= min(25.0, clipping_ratio * 500.0)
    score = round(max(0.0, min(100.0, score)), 1)

    return {
        "usable": usable,
        "quality_status": status,
        "audio_quality_score": score,
        "warnings": warnings,
        "metrics": {
            "file_size_bytes": file_size,
            "duration_sec": round(duration_sec, 2),
            "sample_rate": sample_rate,
            "channels": channels,
            "rms_level": round(rms, 4),
            "peak_level": round(peak, 4),
            "clipping_ratio": round(clipping_ratio, 4),
            "estimated_snr_db": snr_db,
        },
    }
