# SAARTHI AI — Unified Multimodal Intelligence Platform

**Tagline:** One Intelligence Platform. Multiple Real-World Domains.  
**Competition:** EY Techathon 7.0 — Problem Statement 2 (AI for Every Worker)

## Quick Start (Windows / XAMPP)
```powershell
cd C:\Users\DELL\Desktop\SAARTHI-AI
.\start-saarthi.ps1
```
Then open **http://127.0.0.1:8080** in your browser.

### Demo Accounts (Password: `Saarthi@2026`)
| Role | Email |
|---|---|
| Nurse / Frontline Worker | `nurse@saarthi.demo` |
| Doctor / Authorised Reviewer | `doctor@saarthi.demo` |
| Administrator | `admin@saarthi.demo` |
| Agriculture User | `agri@saarthi.demo` |
| Veterinary User | `vet@saarthi.demo` |

## Architecture
- **Frontend (`frontend/`)**: HTML5, CSS3, Bootstrap 5, Chart.js, modular ES6+ JS.
- **Backend (`backend-php/`)**: PHP 8.2 REST API, PDO prepared statements, bcrypt auth, session tokens, RBAC, audit logging, secure file streaming.
- **Database (`database/`)**: MySQL / MariaDB (`saarthi_ai`) — 20+ normalized tables covering tasks, checklists, evidence provenance, validation runs, unresolved issues, escalations, RAG, predictions, reports, and audit logs.
- **AI Service (`python-ai/`)**: FastAPI (`127.0.0.1:8001`) with modular agents:
  - Audio quality analysis (RMS, SNR, clipping, silence) + `faster-whisper` ASR wrapper
  - OpenCV image quality & blur detection (Laplacian variance, brightness, contrast, crop risk)
  - Document extraction (PyMuPDF PDF, python-docx DOCX, TXT) + Tesseract OCR hook
  - Deterministic field extraction with line-level provenance
  - Deterministic validation engine & contradiction detection
  - Domain-isolated TF-IDF + cosine similarity RAG
  - Transparent scikit-learn workflow delay risk estimator
  - 9-section ReportLab PDF **Task-Completion Quality Dossier**

## Run Automated Tests
```powershell
python tests\validation\test_pipeline.py
```

See [HANDOFF.md](HANDOFF.md) and [project.md](project.md) for current build status and continuation notes.
