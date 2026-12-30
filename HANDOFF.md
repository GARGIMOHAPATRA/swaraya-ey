# SAARTHI AI — Account / Session Handoff Guide

## Project Location & Backups
- **Folder:** `C:\Users\DELL\Desktop\SAARTHI-AI`
- **Latest Backup Zip:** `C:\Users\DELL\Desktop\SAARTHI-AI-backup.zip`
- **Pre-upgrade Safety Backup:** `C:\Users\DELL\Desktop\SAARTHI-AI-pre-upgrade-backup.zip`

## One-Click Windows Launch (No Notepad!)
Double-click **`START-SAARTHI.bat`** in `C:\Users\DELL\Desktop\SAARTHI-AI`.
It starts MariaDB (`3306`), runs idempotent DB bootstrap + Migration 002, starts FastAPI (`8001`) and PHP (`8080`), checks occupied ports, and opens **http://127.0.0.1:8080** in your browser.

### Demo Accounts (Password: `Saarthi@2026`)
| Domain / Role | Email | Demo Task |
|---|---|---|
| Healthcare / Nursing | `nurse@saarthi.demo` | `TSK-2026-0001` (Ward 3B discharge check) |
| Doctor / Authorised Reviewer | `doctor@saarthi.demo` | Reviewer & Escalation Queue |
| Veterinary Care | `vet@saarthi.demo` | `TSK-2026-0003` (Dairy Cow FMD check) |
| Plant / Agriculture | `agri@saarthi.demo` | `TSK-2026-0004` (Kharif Paddy leaf check) |
| Administrator | `admin@saarthi.demo` | Users, Audit Logs, All Modules |

## Verification Reports
- `python tests\validation\test_pipeline.py` → **5/5 PASSED**
- `python tests\end-to-end\test_12_cases.py` → **12/12 PASSED** (writes `documentation/evaluation_report.md`)
- `documentation/limitations.md` → honest disclosures (Tesseract OCR binary, optional Whisper weights, synthetic `n=12` logistic model).
