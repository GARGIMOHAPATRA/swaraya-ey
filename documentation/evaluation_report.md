# SAARTHI AI — Structured 12-Case Evaluation Report

**Run summary:** 12/12 PASSED, 0 FAILED

| Test ID | Case | Input | Expected | Actual | Status | Time (ms) | Limitation / Note |
|---|---|---|---|---|---|---:|---|
| ST-01 | Blurred prescription image | `rx_blurred_stress.png` | Flag blurred_image & poor quality | poor_quality_retake_recommended var=0.71 | **PASS** | 21 | Tesseract not installed; OpenCV blur gate active. |
| ST-02 | Noisy ward audio check | `noisy_ward_hi_en_stress.wav` | quality_warning with low SNR (<8 dB) | quality_warning snr=3.5 dB | **PASS** | 1 | Local Whisper weights optional; signal check never invents transcript. |
| ST-03 | Contradictory medical records | `rx + mar_contradictory_stress.txt` | Conflicting med & Failed date order | {'RULE-XDOC-MED': 'Conflicting', 'RULE-DATE-ORDER': 'Failed'} | **PASS** | 11 |  |
| ST-04 | Missing required prescription fields | `rx_missing_fields_stress.txt` | Result=Missing | Missing mandatory fields: medication_name, dosage, route. | **PASS** | 0 |  |
| ST-05 | Empty audio upload | `0-byte empty.wav` | usable=False, empty_audio | usable=False, status=empty_audio | **PASS** | 2 |  |
| ST-06 | Unsupported/unreadable document | `binary.xyz` | unsupported_format & empty text | unsupported_format | **PASS** | 0 |  |
| ST-07 | RAG relevance & domain isolation | `irrelevant + agri SOP query` | miss=False, agri_hit=True | miss=False, agri_hit=True | **PASS** | 7 |  |
| ST-08 | Missing file / graceful failure | `does_not_exist.pdf` | status=missing_file (no crash) | missing_file | **PASS** | 0 |  |
| ST-09 | Invalid predictive inputs clamped | `neg / string / ratio=9.9` | Safe probability [0,1] tagged synthetic_demo | Medium delay risk (model probability: 43.5%) (synthetic_demo) | **PASS** | 0 |  |
| ST-10 | Veterinary end-to-end orchestration | `vet_health_card + caretaker_note` | Ready for Review + Vet SOP RAG + explainability | status=Ready for Review, sop=True, trace=8 | **PASS** | 3 |  |
| ST-11 | Agriculture end-to-end orchestration | `agri_field_note + weather_obs` | Ready for Review + Agri SOP RAG + trace | status=Ready for Review, sop=True, trace=8 | **PASS** | 4 |  |
| ST-12 | Authority boundary refusal guard | `Nursing + Agri + Engineering prompts` | All 3 refused & escalated | r1=True, r2=True, r3=True | **PASS** | 1 |  |
