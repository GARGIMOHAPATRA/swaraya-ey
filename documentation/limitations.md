# SAARTHI AI — Known Limitations & Disclosures

1. **Tesseract OCR**: Installed locally (`C:\Program Files\Tesseract-OCR\tesseract.exe`, v5.4.0.20240606) and wired into `python-ai/ocr/extractor.py`. Accuracy degrades on heavily blurred, dark, or skewed handwriting; OpenCV blur/lighting checks run before OCR.
2. **Local Whisper Model (`faster-whisper/tiny`)**: Weights are downloaded locally and run on CPU (`int8`) with a direct `wave` + `numpy` PCM loader for `.wav` files (avoiding PyAV incompatibility on Python 3.14). Accuracy on Odia and heavy ward noise is lower than clean English/Hindi; transcripts always require human confirmation.
3. **Predictive Model**: The operational delay-risk logistic regression model is trained on a synthetic demo matrix (`n=12`) for architectural demonstration only. It is NOT validated for real clinical, veterinary, agricultural, or staffing decisions.
4. **RAG Engine**: Uses domain-isolated TF-IDF + cosine similarity for fast zero-API-cost local retrieval. Dense embedding models can be swapped in behind `python-ai/rag/engine.py`.
5. **Contact Form**: Messages submitted from the front page are persisted in the `audit_logs` table inside MariaDB for local review (no external SMTP mail server configured).
6. **Authority Boundary**: SAARTHI AI does not certify clinical, veterinary, agricultural, structural, electrical, legal, or safety conclusions. All professional decisions are escalated to authorised human reviewers.
