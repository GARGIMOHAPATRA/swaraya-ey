-- =====================================================================
-- Migration 002: Complete Veterinary & Plant/Agriculture Guided Workflows
-- Safe to re-run (uses INSERT IGNORE). Preserves existing nursing tasks.
-- =====================================================================

USE saarthi_ai;

-- Agriculture Checklist Items (template_id = 3: AGR-CROP-OBS-01)
INSERT IGNORE INTO task_checklists (id, template_id, step_order, item_code, title, description, required_evidence_type, is_mandatory) VALUES
(9,  3, 1, 'AGR-01', 'Confirm crop & field plot reference', 'Verify plot ID, crop variety, and growth stage across field note and image metadata.', 'document', 1),
(10, 3, 2, 'AGR-02', 'Capture daylight leaf / plant photo', 'Upload a clear, unblurred daylight photo with leaf filling ~50% of frame.', 'image', 1),
(11, 3, 3, 'AGR-03', 'Record farmer spoken observation', 'Capture voice note (English, Hindi, Odia, or code-mixed) describing visible symptoms.', 'audio', 1),
(12, 3, 4, 'AGR-04', 'Verify weather & irrigation notes', 'Document recent rainfall, humidity, or watering changes if available.', 'document', 0),
(13, 3, 5, 'AGR-05', 'Run deterministic checks & SOP retrieval', 'Execute missing/conflict validation and retrieve approved Agriculture SOP guidance.', 'system', 1),
(14, 3, 6, 'AGR-06', 'Escalate disease/treatment requests & export dossier', 'Route suspected outbreaks or chemical treatment requests to agricultural officer.', 'report', 1);

-- Agriculture Required Fields (template_id = 3)
INSERT IGNORE INTO task_required_fields (template_id, field_key, field_label, data_type, is_required, expected_source, help_text) VALUES
(3, 'plot_ref', 'Plot / Field Reference', 'string', 1, 'Field Note', 'e.g. CROP-OD-01'),
(3, 'crop_name', 'Crop Name', 'string', 1, 'Field Note', 'e.g. Paddy (Rice), Tomato'),
(3, 'growth_stage', 'Growth Stage', 'string', 1, 'Field Note', 'e.g. Tillering, Flowering'),
(3, 'visible_symptom', 'Visible Symptom Description', 'string', 1, 'Field Note / Audio', 'Observed only; NOT a confirmed diagnosis'),
(3, 'observation_date', 'Observation Date', 'date', 1, 'Field Note', 'YYYY-MM-DD'),
(3, 'location', 'Village / District', 'string', 0, 'Field Note', 'Plot location');

-- Agriculture Validation Rules (template_id = 3)
INSERT IGNORE INTO validation_rules (template_id, rule_code, rule_name, rule_type, config_json, severity, description) VALUES
(3, 'AGR-RULE-REQ', 'All mandatory crop observation fields extracted', 'required_fields', '{"fields":["plot_ref","crop_name","growth_stage","visible_symptom","observation_date"]}', 'critical', 'Ensures core crop observation fields are present before expert review.'),
(3, 'AGR-RULE-XDOC', 'Cross-document plot reference match', 'cross_doc_match', '{"field":"plot_ref"}', 'critical', 'Flags conflicting plot IDs across field notes and images.'),
(3, 'AGR-RULE-EVID', 'At least 2 supporting evidence items', 'evidence_presence', '{"min_count":2}', 'warning', 'Requires field note plus leaf photo or spoken observation.');

-- Veterinary Checklist Items (template_id = 4: VET-VACC-CHK-01)
INSERT IGNORE INTO task_checklists (id, template_id, step_order, item_code, title, description, required_evidence_type, is_mandatory) VALUES
(15, 4, 1, 'VET-01', 'Verify animal ID, species & breed', 'Match animal reference tag across health card and owner notes.', 'document', 1),
(16, 4, 2, 'VET-02', 'Upload vaccination / deworming card', 'Clear photo or document showing prior vaccine dates and batch if visible.', 'image_or_pdf', 1),
(17, 4, 3, 'VET-03', 'Record caretaker spoken observation', 'Voice observation of appetite, mobility, or visible concerns.', 'audio', 1),
(18, 4, 4, 'VET-04', 'Verify last vaccination & due date', 'Check calendar-based booster reminder (NOT an ML prediction).', 'document', 1),
(19, 4, 5, 'VET-05', 'Run deterministic checks & Vet SOP retrieval', 'Execute missing/conflict checks and retrieve approved Veterinary SOP.', 'system', 1),
(20, 4, 6, 'VET-06', 'Escalate clinical questions & export dossier', 'Route diagnosis or medicine prescribing requests to a licensed veterinarian.', 'report', 1);

-- Veterinary Required Fields (template_id = 4)
INSERT IGNORE INTO task_required_fields (template_id, field_key, field_label, data_type, is_required, expected_source, help_text) VALUES
(4, 'animal_ref', 'Animal Reference ID', 'string', 1, 'Health Card', 'e.g. VET-COW-01'),
(4, 'species', 'Species', 'string', 1, 'Health Card', 'e.g. Cattle, Goat, Poultry'),
(4, 'breed', 'Breed', 'string', 0, 'Health Card', 'If recorded'),
(4, 'vaccine_name', 'Vaccine / Dewormer Name', 'string', 1, 'Vaccination Card', 'As written on card'),
(4, 'last_vaccine_date', 'Last Vaccination Date', 'date', 1, 'Vaccination Card', 'YYYY-MM-DD'),
(4, 'observed_symptom', 'Observed Symptom / Note', 'string', 1, 'Caretaker Note / Audio', 'Observed only; NOT a clinical diagnosis');

-- Veterinary Validation Rules (template_id = 4)
INSERT IGNORE INTO validation_rules (template_id, rule_code, rule_name, rule_type, config_json, severity, description) VALUES
(4, 'VET-RULE-REQ', 'All mandatory veterinary record fields extracted', 'required_fields', '{"fields":["animal_ref","species","vaccine_name","last_vaccine_date","observed_symptom"]}', 'critical', 'Verifies required animal identification and vaccination details are present.'),
(4, 'VET-RULE-XDOC', 'Cross-document animal ID match', 'cross_doc_match', '{"field":"animal_ref"}', 'critical', 'Detects contradictory animal IDs across health card and notes.'),
(4, 'VET-RULE-EVID', 'At least 2 supporting evidence items', 'evidence_presence', '{"min_count":2}', 'warning', 'Requires vaccination card plus caretaker observation or photo.');

-- Seed realistic fictional demo tasks for Veterinary & Agriculture
INSERT IGNORE INTO tasks (id, task_ref, template_id, domain_id, title, subject_ref, assigned_to, created_by, status, current_step, notes, is_demo_data, stress_tag) VALUES
(3, 'TSK-2026-0003', 4, 4, 'Dairy Cow FMD Booster & Health Card Check', 'VET-COW-01', 5, 5, 'In Progress', 2,
 'Fictional veterinary demo: verify Jersey Cross health card, FMD vaccination reminder, and mild appetite observation. Escalate clinical questions to licensed vet.', 1, 'Veterinary workflow demo'),
(4, 'TSK-2026-0004', 3, 3, 'Kharif Paddy Leaf Yellowing Field Inspection', 'CROP-OD-01', 4, 4, 'In Progress', 2,
 'Fictional plant/agriculture demo: document visible leaf yellowing on paddy plot CROP-OD-01. Do NOT prescribe pesticide autonomously.', 1, 'Plant observation demo');

-- Initialize checklist progress for Veterinary demo task 3
INSERT IGNORE INTO task_checklist_progress (task_id, checklist_item_id, status, worker_note) VALUES
(3, 15, 'verified', 'Animal tag VET-COW-01 confirmed'),
(3, 16, 'pending', 'Upload vaccination card or load Vet demo pack'),
(3, 17, 'pending', 'Record caretaker voice note'),
(3, 18, 'pending', 'Check scheduled FMD booster reminder'),
(3, 19, 'pending', 'Run 9-Agent Pipeline'),
(3, 20, 'pending', 'Generate Veterinary PDF dossier');

-- Initialize checklist progress for Agriculture demo task 4
INSERT IGNORE INTO task_checklist_progress (task_id, checklist_item_id, status, worker_note) VALUES
(4, 9, 'verified', 'Plot CROP-OD-01 confirmed'),
(4, 10, 'pending', 'Upload daylight leaf photo or load Agri demo pack'),
(4, 11, 'pending', 'Record farmer spoken note'),
(4, 12, 'pending', 'Add recent rainfall/irrigation note'),
(4, 13, 'pending', 'Run 9-Agent Pipeline'),
(4, 14, 'pending', 'Generate Agriculture PDF dossier');
