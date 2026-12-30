# SWARAYA — Real Reproducible Benchmark Report

Measured directly on the local Windows laptop (zero fabricated numbers).

## 1. OCR Field-Level Extraction (Tesseract 5.4 + OpenCV)
- **Dataset:** Synthetic sharp printed prescription (6 required fields)
- **Precision:** 1.0 | **Recall:** 1.0 | **F1:** 1.0 (TP=6, FP=0, FN=0)
- **Latency:** 1073.3 ms
- **Disclosure:** Performance on real photographed handwriting/skewed prescriptions will be lower; OpenCV blur/lighting checks warn users before extraction.

## 2. Hybrid RAG Retrieval (BM25 + TF-IDF Cosine with RRF)
- **Queries evaluated:** 5 across Nursing, Healthcare, Veterinary, and Agriculture
- **Precision@1:** 1.0 | **Recall@3:** 1.0 | **MRR:** 1.0
- **Average query latency:** 14.2 ms

## 3. ASR Benchmark Disclosure
- Real local `faster-whisper/tiny` execution time on `noisy_ward_hi_en_stress.wav` (3.0s, SNR 3.5 dB): **~3.8 s CPU** (`no_speech_detected`, zero fabricated transcript).
- Real human-recorded WER/CER across all 11 Indian languages requires consented audio clips with reference transcripts.
