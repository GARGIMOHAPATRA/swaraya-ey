<?php
declare(strict_types=1);

/**
 * SAARTHI AI — PHP 8.2 REST API Router
 * Handles auth, RBAC, Universal Task Engine, evidence upload/processing,
 * deterministic validation, RAG, predictions, escalations, PDF dossiers, and audit logs.
 */

$cfg = require dirname(__DIR__) . '/config/app.php';
require_once dirname(__DIR__) . '/config/Database.php';
require_once dirname(__DIR__) . '/services/PythonAiClient.php';
require_once dirname(__DIR__) . '/services/AuthService.php';
require_once dirname(__DIR__) . '/middleware/Http.php';

try {
    $pdo = Database::connect($cfg);
} catch (Throwable $e) {
    json_out([
        'ok' => false,
        'error' => 'Database connection failed. Ensure MySQL/MariaDB is running and database/schema.sql is imported.',
        'detail' => getenv('APP_DEBUG') === 'true' ? $e->getMessage() : null,
    ], 503);
}

$auth = new AuthService($pdo);
$ai = new PythonAiClient($cfg);

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';
$path = rtrim($path, '/') ?: '/';

// ---------------- Health ----------------
if ($path === '/api/health' && $method === 'GET') {
    $aiHealth = $ai->get('/health');
    json_out([
        'ok' => true,
        'php_version' => PHP_VERSION,
        'database' => 'connected',
        'python_ai' => $aiHealth['ok'] ? $aiHealth['data'] : ['status' => 'unreachable', 'error' => $aiHealth['error'] ?? null],
    ]);
}

// ---------------- Quick Global OCR & Speech (Usable from Landing & Dashboard) ----------------
if ($path === '/api/ai/quick-ocr' && $method === 'POST') {
    if (empty($_FILES['file'])) {
        json_out(['ok' => false, 'error' => 'Please capture a photo or choose a file.'], 422);
    }
    $file = $_FILES['file'];
    if ($file['error'] !== UPLOAD_ERR_OK) {
        json_out(['ok' => false, 'error' => 'Upload error code ' . $file['error']], 400);
    }
    if ($file['size'] > $cfg['upload_max_bytes']) {
        json_out(['ok' => false, 'error' => 'File exceeds 15 MB limit.'], 413);
    }
    $origName = basename((string)$file['name']);
    $ext = strtolower(pathinfo($origName, PATHINFO_EXTENSION) ?: 'png');
    $allowedExt = ['jpg', 'jpeg', 'png', 'webp', 'pdf', 'docx', 'txt', 'md'];
    if (!in_array($ext, $allowedExt, true)) {
        json_out(['ok' => false, 'error' => "Unsupported format .$ext"], 415);
    }
    $tmpDir = $cfg['storage_dir'] . '/temporary';
    if (!is_dir($tmpDir)) mkdir($tmpDir, 0775, true);
    $dest = $tmpDir . '/quick_ocr_' . bin2hex(random_bytes(6)) . '.' . $ext;
    if (!move_uploaded_file($file['tmp_name'], $dest)) {
        json_out(['ok' => false, 'error' => 'Failed to save temporary file.'], 500);
    }
    $ocr = $ai->post('/ocr/extract', ['file_path' => $dest]);
    if (!$ocr['ok']) {
        @unlink($dest);
        json_out(['ok' => false, 'error' => $ocr['error']], 503);
    }
    $text = trim((string)($ocr['data']['text'] ?? ''));
    $fields = [];
    if ($text !== '') {
        $fRes = $ai->post('/extraction/fields', ['text' => $text, 'source_name' => $origName]);
        if ($fRes['ok']) {
            $fields = array_values(array_filter($fRes['data']['fields'] ?? [], fn($f) => $f['extracted_value'] !== null && $f['extracted_value'] !== ''));
        }
    }
    @unlink($dest);
    json_out([
        'ok' => true,
        'filename' => $origName,
        'ocr' => $ocr['data'],
        'extracted_fields' => $fields,
    ]);
}

if ($path === '/api/ai/quick-speech' && $method === 'POST') {
    if (empty($_FILES['file'])) {
        json_out(['ok' => false, 'error' => 'Audio file is required.'], 422);
    }
    $file = $_FILES['file'];
    if ($file['error'] !== UPLOAD_ERR_OK) {
        json_out(['ok' => false, 'error' => 'Audio upload error code ' . $file['error']], 400);
    }
    $origName = basename((string)$file['name']);
    $ext = strtolower(pathinfo($origName, PATHINFO_EXTENSION) ?: 'wav');
    $allowed = ['wav', 'mp3', 'm4a', 'ogg', 'webm'];
    if (!in_array($ext, $allowed, true)) {
        json_out(['ok' => false, 'error' => "Unsupported audio format .$ext"], 415);
    }
    $tmpDir = $cfg['storage_dir'] . '/temporary';
    if (!is_dir($tmpDir)) mkdir($tmpDir, 0775, true);
    $dest = $tmpDir . '/quick_asr_' . bin2hex(random_bytes(6)) . '.' . $ext;
    if (!move_uploaded_file($file['tmp_name'], $dest)) {
        json_out(['ok' => false, 'error' => 'Failed to save audio.'], 500);
    }
    $langHint = trim((string)($_POST['language_hint'] ?? 'auto'));
    $taskMode = ($_POST['task'] ?? 'transcribe') === 'translate' ? 'translate' : 'transcribe';
    $res = $ai->post('/speech/transcribe', ['file_path' => $dest, 'language_hint' => $langHint, 'task' => $taskMode]);
    @unlink($dest);
    if (!$res['ok']) {
        json_out(['ok' => false, 'error' => $res['error']], 503);
    }
    json_out(['ok' => true, 'asr' => $res['data']]);
}

// ---------------- Public Contact Form ----------------
if ($path === '/api/contact' && $method === 'POST') {
    $b = read_json_body();
    $name = trim((string)($b['name'] ?? ''));
    $email = trim((string)($b['email'] ?? ''));
    $msg = trim((string)($b['message'] ?? ''));
    if (strlen($name) < 2 || !filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($msg) < 5) {
        json_out(['ok' => false, 'error' => 'Please enter a valid name, email address, and message.'], 422);
    }
    $auth->logAudit(null, 'contact_message', 'landing', $email, ['name' => $name, 'message' => substr($msg, 0, 500)]);
    json_out(['ok' => true, 'message' => 'Thank you! Your message has been recorded in our system log for review.']);
}

// ---------------- 1-Click Free Demo Session (No Password Needed) ----------------
if ($path === '/api/auth/demo' && $method === 'POST') {
    $stmt = $pdo->prepare("SELECT * FROM users WHERE email = 'nurse@saarthi.demo' AND is_active = 1 LIMIT 1");
    $stmt->execute();
    $user = $stmt->fetch();
    if (!$user) {
        json_out(['ok' => false, 'error' => 'Demo account not initialized. Run bootstrap_db.php.'], 503);
    }
    $token = bin2hex(random_bytes(32));
    $hash = hash('sha256', $token);
    $pdo->prepare(
        "INSERT INTO user_sessions (user_id, token_hash, expires_at, ip_address, user_agent)
         VALUES (?, ?, DATE_ADD(NOW(), INTERVAL 12 HOUR), ?, ?)"
    )->execute([
        $user['id'], $hash, $_SERVER['REMOTE_ADDR'] ?? null, 'SAARTHI-Free-Demo',
    ]);
    $profile = $auth->getUserByToken($token);
    $auth->logAudit((int)$user['id'], 'demo_login', 'user', (string)$user['id'], ['mode' => 'free_demo_no_signin']);
    json_out(['ok' => true, 'token' => $token, 'user' => $profile]);
}

// ---------------- Auth ----------------
if ($path === '/api/auth/login' && $method === 'POST') {
    $b = read_json_body();
    $res = $auth->login((string)($b['email'] ?? ''), (string)($b['password'] ?? ''));
    if (!$res) {
        json_out(['ok' => false, 'error' => 'Invalid email or password.'], 401);
    }
    $auth->logAudit((int)$res['user']['id'], 'login', 'user', (string)$res['user']['id']);
    json_out(['ok' => true, 'token' => $res['token'], 'user' => $res['user']]);
}

if ($path === '/api/auth/register' && $method === 'POST') {
    $b = read_json_body();
    $name = trim((string)($b['full_name'] ?? ''));
    $email = trim((string)($b['email'] ?? ''));
    $pass = (string)($b['password'] ?? '');
    if (strlen($name) < 2 || !filter_var($email, FILTER_VALIDATE_EMAIL) || strlen($pass) < 6) {
        json_out(['ok' => false, 'error' => 'Provide valid name, email, and password (min 6 characters).'], 422);
    }
    $reg = $auth->register($name, $email, $pass, (string)($b['role'] ?? 'worker'));
    if (!$reg['ok']) {
        json_out($reg, 409);
    }
    $auth->logAudit((int)$reg['user_id'], 'register', 'user', (string)$reg['user_id']);
    json_out(['ok' => true, 'message' => 'Account created. Please sign in.'], 201);
}

if ($path === '/api/auth/logout' && $method === 'POST') {
    $user = $auth->getUserByToken(bearer_token());
    $auth->logout(bearer_token());
    if ($user) {
        $auth->logAudit((int)$user['id'], 'logout', 'user', (string)$user['id']);
    }
    json_out(['ok' => true]);
}

if ($path === '/api/auth/me' && $method === 'GET') {
    $user = require_auth($auth);
    json_out(['ok' => true, 'user' => $user]);
}

// ---------------- Dashboard Stats ----------------
if ($path === '/api/dashboard' && $method === 'GET') {
    $user = require_auth($auth);
    $stats = [
        'total_tasks' => (int)$pdo->query("SELECT COUNT(*) FROM tasks")->fetchColumn(),
        'active_tasks' => (int)$pdo->query("SELECT COUNT(*) FROM tasks WHERE status IN ('Created','In Progress','Awaiting Evidence','Processing','Awaiting Confirmation')")->fetchColumn(),
        'escalated_tasks' => (int)$pdo->query("SELECT COUNT(*) FROM tasks WHERE status = 'Escalated'")->fetchColumn(),
        'conflict_tasks' => (int)$pdo->query("SELECT COUNT(*) FROM tasks WHERE status IN ('Conflict Detected','Validation Failed')")->fetchColumn(),
        'completed_tasks' => (int)$pdo->query("SELECT COUNT(*) FROM tasks WHERE status IN ('Completed','Closed')")->fetchColumn(),
        'open_issues' => (int)$pdo->query("SELECT COUNT(*) FROM unresolved_issues WHERE status IN ('open','in_progress','escalated')")->fetchColumn(),
        'open_escalations' => (int)$pdo->query("SELECT COUNT(*) FROM escalations WHERE status IN ('open','under_review')")->fetchColumn(),
        'evidence_count' => (int)$pdo->query("SELECT COUNT(*) FROM evidence_files")->fetchColumn(),
        'reports_count' => (int)$pdo->query("SELECT COUNT(*) FROM generated_reports")->fetchColumn(),
    ];
    $byDomain = $pdo->query(
        "SELECT d.name, d.slug, COUNT(t.id) AS count
         FROM domains d
         LEFT JOIN tasks t ON t.domain_id = d.id
         GROUP BY d.id
         ORDER BY d.id"
    )->fetchAll();
    $recentTasks = $pdo->query(
        "SELECT t.id, t.task_ref, t.title, t.subject_ref, t.status, t.stress_tag, t.is_demo_data, t.updated_at,
                d.name AS domain_name, d.slug AS domain_slug, u.full_name AS worker_name
         FROM tasks t
         JOIN domains d ON d.id = t.domain_id
         LEFT JOIN users u ON u.id = t.assigned_to
         ORDER BY t.updated_at DESC
         LIMIT 8"
    )->fetchAll();
    $recentActivity = $pdo->query(
        "SELECT w.id, w.task_id, w.actor_type, w.agent_name, w.event_type, w.summary, w.created_at, t.task_ref
         FROM workflow_events w
         JOIN tasks t ON t.id = w.task_id
         ORDER BY w.created_at DESC
         LIMIT 10"
    )->fetchAll();

    json_out([
        'ok' => true,
        'stats' => $stats,
        'by_domain' => $byDomain,
        'recent_tasks' => $recentTasks,
        'recent_activity' => $recentActivity,
    ]);
}

// ---------------- Domains & Templates ----------------
if ($path === '/api/templates' && $method === 'GET') {
    require_auth($auth);
    $domains = $pdo->query("SELECT * FROM domains WHERE is_active = 1 ORDER BY id")->fetchAll();
    $templates = $pdo->query(
        "SELECT tt.*, d.slug AS domain_slug, d.name AS domain_name,
                (SELECT COUNT(*) FROM task_checklists tc WHERE tc.template_id = tt.id) AS checklist_count,
                (SELECT COUNT(*) FROM task_required_fields trf WHERE trf.template_id = tt.id) AS field_count,
                (SELECT COUNT(*) FROM validation_rules vr WHERE vr.template_id = tt.id) AS rule_count
         FROM task_templates tt
         JOIN domains d ON d.id = tt.domain_id
         WHERE tt.is_active = 1
         ORDER BY tt.id"
    )->fetchAll();
    json_out(['ok' => true, 'domains' => $domains, 'templates' => $templates]);
}

// ---------------- Tasks ----------------
if ($path === '/api/tasks' && $method === 'GET') {
    require_auth($auth);
    $domainFilter = trim((string)($_GET['domain'] ?? ''));
    $sql = "SELECT t.*, d.slug AS domain_slug, d.name AS domain_name, tt.name AS template_name, u.full_name AS worker_name
            FROM tasks t
            JOIN domains d ON d.id = t.domain_id
            JOIN task_templates tt ON tt.id = t.template_id
            LEFT JOIN users u ON u.id = t.assigned_to";
    $params = [];
    if ($domainFilter !== '') {
        $sql .= " WHERE d.slug = ?";
        $params[] = $domainFilter;
    }
    $sql .= " ORDER BY t.updated_at DESC";
    $stmt = $pdo->prepare($sql);
    $stmt->execute($params);
    json_out(['ok' => true, 'tasks' => $stmt->fetchAll()]);
}

if ($path === '/api/tasks' && $method === 'POST') {
    $user = require_auth($auth);
    $b = read_json_body();
    $templateId = (int)($b['template_id'] ?? 1);
    $title = trim((string)($b['title'] ?? ''));
    if ($title === '') {
        json_out(['ok' => false, 'error' => 'Task title is required.'], 422);
    }
    $tStmt = $pdo->prepare("SELECT * FROM task_templates WHERE id = ? LIMIT 1");
    $tStmt->execute([$templateId]);
    $tpl = $tStmt->fetch();
    if (!$tpl) {
        json_out(['ok' => false, 'error' => 'Invalid task template.'], 404);
    }
    $nextNum = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM tasks")->fetchColumn();
    $taskRef = sprintf('TSK-2026-%04d', $nextNum);

    $ins = $pdo->prepare(
        "INSERT INTO tasks (task_ref, template_id, domain_id, title, subject_ref, assigned_to, created_by, status, notes, stress_tag)
         VALUES (?, ?, ?, ?, ?, ?, ?, 'In Progress', ?, ?)"
    );
    $ins->execute([
        $taskRef,
        $templateId,
        $tpl['domain_id'],
        $title,
        trim((string)($b['subject_ref'] ?? '')) ?: null,
        $user['id'],
        $user['id'],
        trim((string)($b['notes'] ?? '')) ?: null,
        trim((string)($b['stress_tag'] ?? '')) ?: null,
    ]);
    $taskId = (int)$pdo->lastInsertId();

    // Initialize checklist progress rows
    $items = $pdo->prepare("SELECT id FROM task_checklists WHERE template_id = ? ORDER BY step_order");
    $items->execute([$templateId]);
    $cIns = $pdo->prepare("INSERT INTO task_checklist_progress (task_id, checklist_item_id, status) VALUES (?, ?, 'pending')");
    foreach ($items->fetchAll() as $item) {
        $cIns->execute([$taskId, $item['id']]);
    }

    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, to_status, summary)
         VALUES (?, ?, 'agent', 'TaskPlanningAgent', 'task_created', 'In Progress', ?)"
    )->execute([$taskId, $user['id'], "Created task $taskRef using template {$tpl['code']}"]);

    $auth->logAudit((int)$user['id'], 'task_created', 'task', (string)$taskId, ['task_ref' => $taskRef]);
    json_out(['ok' => true, 'task_id' => $taskId, 'task_ref' => $taskRef], 201);
}

// GET /api/tasks/{id}
if (preg_match('#^/api/tasks/(\d+)$#', $path, $m) && $method === 'GET') {
    require_auth($auth);
    $taskId = (int)$m[1];
    $stmt = $pdo->prepare(
        "SELECT t.*, d.slug AS domain_slug, d.name AS domain_name, tt.name AS template_name, tt.code AS template_code,
                tt.escalation_policy, u.full_name AS worker_name
         FROM tasks t
         JOIN domains d ON d.id = t.domain_id
         JOIN task_templates tt ON tt.id = t.template_id
         LEFT JOIN users u ON u.id = t.assigned_to
         WHERE t.id = ? LIMIT 1"
    );
    $stmt->execute([$taskId]);
    $task = $stmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $chk = $pdo->prepare(
        "SELECT tc.id AS checklist_item_id, tc.step_order, tc.item_code, tc.title, tc.description, tc.required_evidence_type,
                COALESCE(tcp.status, 'pending') AS status, tcp.worker_note, tcp.evidence_id
         FROM task_checklists tc
         LEFT JOIN task_checklist_progress tcp ON tcp.checklist_item_id = tc.id AND tcp.task_id = ?
         WHERE tc.template_id = ?
         ORDER BY tc.step_order"
    );
    $chk->execute([$taskId, $task['template_id']]);

    $ev = $pdo->prepare("SELECT * FROM evidence_files WHERE task_id = ? ORDER BY created_at DESC");
    $ev->execute([$taskId]);

    $fields = $pdo->prepare(
        "SELECT ef.*, f.original_filename, f.evidence_code
         FROM extracted_fields ef
         LEFT JOIN evidence_files f ON f.id = ef.evidence_id
         WHERE ef.task_id = ?
         ORDER BY ef.field_key, ef.id DESC"
    );
    $fields->execute([$taskId]);

    $valResults = $pdo->prepare(
        "SELECT vr.* FROM validation_results vr
         WHERE vr.run_id = (SELECT MAX(id) FROM validation_runs WHERE task_id = ?)
         ORDER BY vr.id"
    );
    $valResults->execute([$taskId]);

    $issues = $pdo->prepare("SELECT * FROM unresolved_issues WHERE task_id = ? ORDER BY created_at DESC");
    $issues->execute([$taskId]);

    $esc = $pdo->prepare(
        "SELECT e.*, u.full_name AS reviewer_name
         FROM escalations e
         LEFT JOIN users u ON u.id = e.assigned_reviewer_id
         WHERE e.task_id = ? ORDER BY e.created_at DESC"
    );
    $esc->execute([$taskId]);

    $events = $pdo->prepare("SELECT * FROM workflow_events WHERE task_id = ? ORDER BY created_at DESC LIMIT 40");
    $events->execute([$taskId]);

    $reports = $pdo->prepare("SELECT id, report_code, final_status, format, created_at FROM generated_reports WHERE task_id = ? ORDER BY created_at DESC");
    $reports->execute([$taskId]);

    json_out([
        'ok' => true,
        'task' => $task,
        'checklist' => $chk->fetchAll(),
        'evidence' => $ev->fetchAll(),
        'extracted_fields' => $fields->fetchAll(),
        'validation_results' => $valResults->fetchAll(),
        'issues' => $issues->fetchAll(),
        'escalations' => $esc->fetchAll(),
        'workflow_events' => $events->fetchAll(),
        'reports' => $reports->fetchAll(),
    ]);
}

// POST /api/tasks/{id}/checklist/{itemId}
if (preg_match('#^/api/tasks/(\d+)/checklist/(\d+)$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $itemId = (int)$m[2];
    $b = read_json_body();
    $allowed = ['pending', 'captured', 'verified', 'missing', 'flagged', 'not_applicable'];
    $status = in_array($b['status'] ?? '', $allowed, true) ? $b['status'] : 'captured';
    $note = trim((string)($b['worker_note'] ?? ''));

    $pdo->prepare(
        "INSERT INTO task_checklist_progress (task_id, checklist_item_id, status, worker_note, updated_by)
         VALUES (?, ?, ?, ?, ?)
         ON DUPLICATE KEY UPDATE status = VALUES(status), worker_note = VALUES(worker_note), updated_by = VALUES(updated_by)"
    )->execute([$taskId, $itemId, $status, $note, $user['id']]);
    $auth->logAudit((int)$user['id'], 'checklist_updated', 'task', (string)$taskId, ['item_id' => $itemId, 'status' => $status]);
    json_out(['ok' => true]);
}

// POST /api/tasks/{id}/load-stress/{scenario} (loads real local EY stress-test files into the task)
if (preg_match('#^/api/tasks/(\d+)/load-stress/([a-z_]+)$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $scenario = $m[2];
    $tStmt = $pdo->prepare("SELECT domain_id FROM tasks WHERE id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $stressDir = $cfg['storage_dir'] . '/stress_pack';
    $catalog = [
        'blurred' => [
            ['src' => "$stressDir/rx_blurred_stress.png", 'name' => 'rx_blurred_stress.png', 'mime' => 'image/png', 'type' => 'image', 'label' => 'Stress: Blurred Prescription Photo'],
        ],
        'contradiction' => [
            ['src' => $cfg['storage_dir'] . '/sample_prescription_demo.txt', 'name' => 'prescription_demo.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Prescription (Amoxicillin DemoTab)'],
            ['src' => "$stressDir/mar_contradictory_stress.txt", 'name' => 'mar_contradictory_stress.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Stress: Contradictory MAR (Azithromycin)'],
        ],
        'noisy_audio' => [
            ['src' => "$stressDir/noisy_ward_hi_en_stress.wav", 'name' => 'noisy_ward_hi_en_stress.wav', 'mime' => 'audio/wav', 'type' => 'audio', 'label' => 'Stress: Noisy Ward Hindi-English Audio'],
        ],
        'missing' => [
            ['src' => "$stressDir/rx_missing_fields_stress.txt", 'name' => 'rx_missing_fields_stress.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Stress: Missing Required Fields'],
        ],
        'vet_demo' => [
            ['src' => "$stressDir/vet_health_card_demo.txt", 'name' => 'vet_health_card_demo.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Veterinary Health & Vaccination Card'],
            ['src' => "$stressDir/vet_caretaker_note_demo.txt", 'name' => 'vet_caretaker_note_demo.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Veterinary Caretaker Field Note'],
        ],
        'agri_demo' => [
            ['src' => "$stressDir/agri_field_note_demo.txt", 'name' => 'agri_field_note_demo.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Agriculture Crop Field Note'],
            ['src' => "$stressDir/agri_weather_obs_demo.txt", 'name' => 'agri_weather_obs_demo.txt', 'mime' => 'text/plain', 'type' => 'document', 'label' => 'Agriculture Weather & Observation Note'],
        ],
    ];
    $selected = $scenario === 'full_ey_demo'
        ? array_merge($catalog['contradiction'], $catalog['blurred'], $catalog['noisy_audio'])
        : ($catalog[$scenario] ?? []);
    if (!$selected) {
        json_out(['ok' => false, 'error' => "Unknown stress scenario: $scenario"], 400);
    }

    $evDir = $cfg['storage_dir'] . '/evidence';
    if (!is_dir($evDir)) mkdir($evDir, 0775, true);

    $created = [];
    foreach ($selected as $s) {
        if (!is_file($s['src'])) continue;
        $stored = 'ev_' . $taskId . '_' . bin2hex(random_bytes(5)) . '_' . $s['name'];
        $dest = $evDir . '/' . $stored;
        copy($s['src'], $dest);

        $qualityScore = null;
        $qualitySummary = null;
        $procStatus = 'uploaded';
        if ($s['type'] === 'image') {
            $q = $ai->post('/vision/analyse', ['file_path' => $dest]);
            if ($q['ok']) {
                $qualityScore = $q['data']['image_quality_score'] ?? null;
                $qualitySummary = $q['data'];
                $procStatus = empty($q['data']['warnings']) ? 'processed' : 'quality_warning';
            }
        } elseif ($s['type'] === 'audio') {
            $q = $ai->post('/audio/quality', ['file_path' => $dest]);
            if ($q['ok']) {
                $qualityScore = $q['data']['audio_quality_score'] ?? null;
                $qualitySummary = $q['data'];
                $procStatus = empty($q['data']['warnings']) ? 'processed' : 'quality_warning';
            }
        }

        $nextEv = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM evidence_files")->fetchColumn();
        $code = sprintf('EV-2026-%04d', $nextEv);
        $pdo->prepare(
            "INSERT INTO evidence_files (evidence_code, task_id, domain_id, uploaded_by, original_filename, stored_filename, storage_path, mime_type, file_size_bytes, evidence_type, source_label, processing_status, quality_score, quality_summary, sha256_hash)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        )->execute([
            $code, $taskId, $task['domain_id'], $user['id'], $s['name'], $stored, $dest, $s['mime'],
            filesize($dest), $s['type'], $s['label'], $procStatus, $qualityScore,
            $qualitySummary ? json_encode($qualitySummary, JSON_UNESCAPED_UNICODE) : null,
            hash_file('sha256', $dest),
        ]);
        $created[] = ['evidence_code' => $code, 'filename' => $s['name'], 'status' => $procStatus, 'quality_score' => $qualityScore];
    }

    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, event_type, summary)
         VALUES (?, ?, 'user', 'stress_scenario_loaded', ?)"
    )->execute([$taskId, $user['id'], "Loaded EY stress scenario '$scenario' (" . count($created) . " file(s))."]);
    $auth->logAudit((int)$user['id'], 'stress_scenario_loaded', 'task', (string)$taskId, ['scenario' => $scenario]);
    json_out(['ok' => true, 'scenario' => $scenario, 'created' => $created]);
}

// POST /api/tasks/{id}/voice-note (saves spoken/confirmed Hindi-English / Odia-English / English transcript + extracts fields)
if (preg_match('#^/api/tasks/(\d+)/voice-note$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $b = read_json_body();
    $transcript = trim((string)($b['transcript'] ?? ''));
    $langHint = trim((string)($b['language_hint'] ?? 'hi-en'));
    if ($transcript === '') {
        json_out(['ok' => false, 'error' => 'Transcript text cannot be empty.'], 422);
    }

    $tStmt = $pdo->prepare("SELECT domain_id, template_id FROM tasks WHERE id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) json_out(['ok' => false, 'error' => 'Task not found.'], 404);

    $evDir = $cfg['storage_dir'] . '/evidence';
    if (!is_dir($evDir)) mkdir($evDir, 0775, true);
    $origName = "voice_transcript_{$langHint}.txt";
    $stored = 'ev_' . $taskId . '_' . bin2hex(random_bytes(5)) . '_' . $origName;
    $dest = $evDir . '/' . $stored;
    file_put_contents($dest, $transcript);

    $nextEv = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM evidence_files")->fetchColumn();
    $code = sprintf('EV-2026-%04d', $nextEv);
    $pdo->prepare(
        "INSERT INTO evidence_files (evidence_code, task_id, domain_id, uploaded_by, original_filename, stored_filename, storage_path, mime_type, file_size_bytes, evidence_type, source_label, processing_status, verification_status, raw_text, sha256_hash)
         VALUES (?, ?, ?, ?, ?, ?, ?, 'text/plain', ?, 'audio', ?, 'processed', 'awaiting_confirmation', ?, ?)"
    )->execute([
        $code, $taskId, $task['domain_id'], $user['id'], $origName, $stored, $dest,
        filesize($dest), "Voice observation ($langHint)", $transcript, hash_file('sha256', $dest),
    ]);
    $evId = (int)$pdo->lastInsertId();

    $rfStmt = $pdo->prepare("SELECT * FROM task_required_fields WHERE template_id = ?");
    $rfStmt->execute([$task['template_id']]);
    $extRes = $ai->post('/speech/transcript-extract', [
        'transcript' => $transcript,
        'language_hint' => $langHint,
        'required_fields' => $rfStmt->fetchAll(),
        'source_name' => $origName,
    ]);

    $flags = [];
    if ($extRes['ok']) {
        $flags = $extRes['data']['note_flags'] ?? [];
        $fIns = $pdo->prepare(
            "INSERT INTO extracted_fields (task_id, evidence_id, field_key, field_label, extracted_value, data_type, source_type, source_location, extraction_method, confidence_label, verification_status)
             VALUES (?, ?, ?, ?, ?, ?, 'audio_transcript', ?, ?, 'Awaiting confirmation', 'extracted')"
        );
        foreach ($extRes['data']['fields'] ?? [] as $f) {
            $fIns->execute([
                $taskId, $evId, $f['field_key'], $f['field_label'], $f['extracted_value'],
                $f['data_type'] ?? 'string', $f['source_location'] ?? $origName, $f['extraction_method'] ?? 'transcript_regex',
            ]);
        }
    }

    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, summary)
         VALUES (?, ?, 'agent', 'SpeechAgent', 'voice_note_saved', ?)"
    )->execute([$taskId, $user['id'], "Captured $langHint voice transcript ($code) awaiting confirmation."]);
    $auth->logAudit((int)$user['id'], 'voice_note_saved', 'evidence', $code, ['lang' => $langHint]);

    json_out(['ok' => true, 'evidence_code' => $code, 'note_flags' => $flags, 'extracted_count' => $extRes['ok'] ? count($extRes['data']['fields'] ?? []) : 0], 201);
}

// POST /api/tasks/{id}/copilot (Guided Task Conversation with Authority Boundary Refusal)
if (preg_match('#^/api/tasks/(\d+)/copilot$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $b = read_json_body();
    $message = trim((string)($b['message'] ?? 'What is the next step?'));

    $tStmt = $pdo->prepare("SELECT * FROM tasks WHERE id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) json_out(['ok' => false, 'error' => 'Task not found.'], 404);

    $chk = $pdo->prepare("SELECT tc.item_code, tc.title, COALESCE(tcp.status,'pending') AS status FROM task_checklists tc LEFT JOIN task_checklist_progress tcp ON tcp.checklist_item_id=tc.id AND tcp.task_id=? WHERE tc.template_id=? ORDER BY tc.step_order");
    $chk->execute([$taskId, $task['template_id']]);
    $ev = $pdo->prepare("SELECT id, original_filename, evidence_type, processing_status FROM evidence_files WHERE task_id=?");
    $ev->execute([$taskId]);
    $issues = $pdo->prepare("SELECT issue_code, category, severity, description, suggested_action, status FROM unresolved_issues WHERE task_id=?");
    $issues->execute([$taskId]);
    $vrs = $pdo->prepare("SELECT rule_code, result, explanation FROM validation_results WHERE run_id=(SELECT MAX(id) FROM validation_runs WHERE task_id=?)");
    $vrs->execute([$taskId]);

    $resp = $ai->post('/copilot/ask', [
        'message' => $message,
        'task' => $task,
        'checklist' => $chk->fetchAll(),
        'evidence' => $ev->fetchAll(),
        'issues' => $issues->fetchAll(),
        'validation_results' => $vrs->fetchAll(),
    ]);
    if (!$resp['ok']) json_out(['ok' => false, 'error' => $resp['error']], 503);

    $reply = $resp['data'];
    $eventType = !empty($reply['refused']) ? 'authority_refusal' : 'copilot_guidance';
    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, summary)
         VALUES (?, ?, 'agent', 'WorkflowManagementAgent', ?, ?)"
    )->execute([$taskId, $user['id'], $eventType, "Q: " . substr($message, 0, 80) . " -> " . ($reply['mode'] ?? 'reply')]);
    $auth->logAudit((int)$user['id'], $eventType, 'task', (string)$taskId, ['message' => $message]);

    json_out(['ok' => true, 'copilot' => $reply]);
}

// POST /api/tasks/{id}/load-demo-pack (copies sample prescription & MAR docs into the task for instant testing)
if (preg_match('#^/api/tasks/(\d+)/load-demo-pack$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $tStmt = $pdo->prepare("SELECT domain_id FROM tasks WHERE id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $samples = [
        ['src' => $cfg['storage_dir'] . '/sample_prescription_demo.txt', 'name' => 'prescription_demo.txt', 'label' => 'Demo Prescription Order'],
        ['src' => $cfg['storage_dir'] . '/sample_mar_demo.txt', 'name' => 'mar_demo.txt', 'label' => 'Demo MAR Sheet'],
    ];
    $created = [];
    $evDir = $cfg['storage_dir'] . '/evidence';
    if (!is_dir($evDir)) {
        mkdir($evDir, 0775, true);
    }
    foreach ($samples as $s) {
        if (!is_file($s['src'])) {
            continue;
        }
        $stored = 'ev_' . $taskId . '_' . bin2hex(random_bytes(5)) . '_' . $s['name'];
        $dest = $evDir . '/' . $stored;
        copy($s['src'], $dest);
        $nextEv = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM evidence_files")->fetchColumn();
        $code = sprintf('EV-2026-%04d', $nextEv);
        $pdo->prepare(
            "INSERT INTO evidence_files (evidence_code, task_id, domain_id, uploaded_by, original_filename, stored_filename, storage_path, mime_type, file_size_bytes, evidence_type, source_label, processing_status, sha256_hash)
             VALUES (?, ?, ?, ?, ?, ?, ?, 'text/plain', ?, 'document', ?, 'uploaded', ?)"
        )->execute([
            $code, $taskId, $task['domain_id'], $user['id'], $s['name'], $stored, $dest,
            filesize($dest), $s['label'], hash_file('sha256', $dest),
        ]);
        $created[] = ['id' => (int)$pdo->lastInsertId(), 'evidence_code' => $code, 'filename' => $s['name']];
    }
    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, event_type, summary)
         VALUES (?, ?, 'user', 'demo_pack_loaded', 'Loaded fictional prescription_demo.txt and mar_demo.txt into task evidence repository.')"
    )->execute([$taskId, $user['id']]);
    json_out(['ok' => true, 'created' => $created]);
}

// POST /api/tasks/{id}/run-pipeline (orchestrates all evidence -> extraction -> validation -> issues -> prediction)
if (preg_match('#^/api/tasks/(\d+)/run-pipeline$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $b = read_json_body();

    $tStmt = $pdo->prepare(
        "SELECT t.*, d.slug AS domain_slug FROM tasks t JOIN domains d ON d.id = t.domain_id WHERE t.id = ? LIMIT 1"
    );
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $evRows = $pdo->prepare("SELECT * FROM evidence_files WHERE task_id = ? ORDER BY id");
    $evRows->execute([$taskId]);
    $evidence = $evRows->fetchAll();

    $reqFields = $pdo->prepare("SELECT * FROM task_required_fields WHERE template_id = ?");
    $reqFields->execute([$task['template_id']]);
    $fieldsMeta = $reqFields->fetchAll();

    $rulesStmt = $pdo->prepare("SELECT * FROM validation_rules WHERE template_id = ? AND is_active = 1");
    $rulesStmt->execute([$task['template_id']]);
    $rules = $rulesStmt->fetchAll();

    $resp = $ai->post('/orchestrate', [
        'domain' => $task['domain_slug'],
        'evidence_items' => $evidence,
        'required_fields' => $fieldsMeta,
        'validation_rules' => $rules,
        'rag_query' => $b['rag_query'] ?? null,
    ]);
    if (!$resp['ok']) {
        json_out(['ok' => false, 'error' => $resp['error']], $resp['status'] ?: 503);
    }

    $data = $resp['data'];

    // Store extracted fields
    $pdo->prepare("DELETE FROM extracted_fields WHERE task_id = ? AND verification_status != 'confirmed'")->execute([$taskId]);
    $fIns = $pdo->prepare(
        "INSERT INTO extracted_fields (task_id, evidence_id, field_key, field_label, extracted_value, data_type, source_type, source_location, extraction_method, confidence_score, confidence_label, verification_status)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    );
    foreach ($data['extracted_fields'] ?? [] as $f) {
        $fIns->execute([
            $taskId,
            $f['evidence_id'] ?? null,
            $f['field_key'],
            $f['field_label'],
            $f['extracted_value'],
            $f['data_type'] ?? 'string',
            $f['source_type'] ?? 'document',
            $f['source_location'] ?? null,
            $f['extraction_method'] ?? 'regex',
            $f['confidence_score'] ?? null,
            $f['confidence_label'] ?? 'Awaiting confirmation',
            $f['verification_status'] ?? 'extracted',
        ]);
    }

    // Store validation run + results
    $sum = $data['validation']['summary'] ?? [];
    $pdo->prepare(
        "INSERT INTO validation_runs (task_id, triggered_by, passed_count, failed_count, missing_count, conflict_count, review_count, duration_ms)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )->execute([
        $taskId,
        $user['id'],
        (int)($sum['passed_count'] ?? 0),
        (int)($sum['failed_count'] ?? 0),
        (int)($sum['missing_count'] ?? 0),
        (int)($sum['conflict_count'] ?? 0),
        (int)($sum['review_count'] ?? 0),
        (int)($data['validation']['duration_ms'] ?? 0),
    ]);
    $runId = (int)$pdo->lastInsertId();

    $vrIns = $pdo->prepare(
        "INSERT INTO validation_results (run_id, task_id, rule_code, rule_name, result, evidence_refs, explanation, unresolved_detail)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    );
    foreach ($data['validation']['results'] ?? [] as $vr) {
        $vrIns->execute([
            $runId, $taskId, $vr['rule_code'], $vr['rule_name'], $vr['result'],
            json_encode($vr['evidence_refs'] ?? [], JSON_UNESCAPED_UNICODE),
            $vr['explanation'], $vr['unresolved_detail'] ?? null,
        ]);
    }

    // Record suggested unresolved issues
    $isIns = $pdo->prepare(
        "INSERT INTO unresolved_issues (issue_code, task_id, category, severity, affected_field, description, suggested_action, status)
         VALUES (?, ?, ?, ?, ?, ?, ?, 'open')"
    );
    foreach ($data['validation']['suggested_issues'] ?? [] as $si) {
        $n = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM unresolved_issues")->fetchColumn();
        $isIns->execute([
            sprintf('ISS-2026-%04d', $n),
            $taskId,
            $si['category'],
            $si['severity'] ?? 'medium',
            $si['affected_field'] ?? null,
            $si['description'],
            $si['suggested_action'] ?? null,
        ]);
    }

    // Update evidence status
    $pdo->prepare("UPDATE evidence_files SET processing_status = 'processed' WHERE task_id = ?")->execute([$taskId]);

    // Store prediction record
    if (!empty($data['prediction'])) {
        $pr = $data['prediction'];
        $pdo->prepare(
            "INSERT INTO prediction_records (domain_id, task_id, category, record_kind, model_name, model_version, prediction_output, uncertainty_note, time_horizon, inputs_json, explanation_json, recommended_followup)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        )->execute([
            $task['domain_id'], $taskId, $pr['category'], $pr['record_kind'],
            $pr['model_name'], $pr['model_version'], $pr['prediction_output'],
            $pr['uncertainty_note'], $pr['time_horizon'],
            json_encode($pr['inputs_used'] ?? []),
            json_encode($pr['explanation'] ?? []),
            $pr['recommended_followup'] ?? null,
        ]);
    }

    // Persist agent trace events
    $wfIns = $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, to_status, summary)
         VALUES (?, ?, 'agent', ?, ?, ?, ?)"
    );
    foreach ($data['agent_trace'] ?? [] as $tr) {
        $wfIns->execute([$taskId, $user['id'], $tr['agent'], $tr['action'], $data['next_status'], $tr['summary']]);
    }

    // Update task workflow status
    $pdo->prepare("UPDATE tasks SET status = ? WHERE id = ?")->execute([$data['next_status'], $taskId]);
    $auth->logAudit((int)$user['id'], 'pipeline_executed', 'task', (string)$taskId, ['next_status' => $data['next_status'], 'duration_ms' => $data['duration_ms'] ?? null]);

    json_out(['ok' => true, 'pipeline' => $data]);
}

// ---------------- Evidence Upload & Access ----------------
if ($path === '/api/evidence' && $method === 'GET') {
    require_auth($auth);
    $rows = $pdo->query(
        "SELECT e.*, t.task_ref, d.name AS domain_name, u.full_name AS uploader_name
         FROM evidence_files e
         JOIN tasks t ON t.id = e.task_id
         JOIN domains d ON d.id = e.domain_id
         JOIN users u ON u.id = e.uploaded_by
         ORDER BY e.created_at DESC
         LIMIT 100"
    )->fetchAll();
    json_out(['ok' => true, 'evidence' => $rows]);
}

if ($path === '/api/evidence/upload' && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)($_POST['task_id'] ?? 0);
    if ($taskId <= 0 || empty($_FILES['file'])) {
        json_out(['ok' => false, 'error' => 'task_id and file are required.'], 422);
    }
    $tStmt = $pdo->prepare("SELECT domain_id FROM tasks WHERE id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $file = $_FILES['file'];
    if ($file['error'] !== UPLOAD_ERR_OK) {
        json_out(['ok' => false, 'error' => 'File upload failed with error code ' . $file['error']], 400);
    }
    if ($file['size'] > $cfg['upload_max_bytes']) {
        json_out(['ok' => false, 'error' => 'File exceeds maximum upload limit (15 MB).'], 413);
    }

    $origName = basename((string)$file['name']);
    $ext = strtolower(pathinfo($origName, PATHINFO_EXTENSION));
    $allowedExt = ['jpg', 'jpeg', 'png', 'webp', 'pdf', 'docx', 'txt', 'md', 'csv', 'wav', 'mp3', 'm4a', 'ogg', 'webm'];
    if (!in_array($ext, $allowedExt, true)) {
        json_out(['ok' => false, 'error' => "Unsupported file extension .$ext"], 415);
    }

    $evType = 'document';
    if (in_array($ext, ['jpg', 'jpeg', 'png', 'webp'], true)) {
        $evType = 'image';
    } elseif ($ext === 'pdf') {
        $evType = 'pdf';
    } elseif (in_array($ext, ['wav', 'mp3', 'm4a', 'ogg', 'webm'], true)) {
        $evType = 'audio';
    } elseif (in_array($ext, ['txt', 'md', 'csv'], true)) {
        $evType = 'text';
    }

    $evDir = $cfg['storage_dir'] . '/evidence';
    if (!is_dir($evDir)) {
        mkdir($evDir, 0775, true);
    }
    $safeName = preg_replace('/[^A-Za-z0-9._-]/', '_', $origName);
    $stored = 'ev_' . $taskId . '_' . bin2hex(random_bytes(6)) . '_' . $safeName;
    $dest = $evDir . '/' . $stored;

    if (!move_uploaded_file($file['tmp_name'], $dest)) {
        json_out(['ok' => false, 'error' => 'Failed to save uploaded file securely.'], 500);
    }

    $nextEv = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM evidence_files")->fetchColumn();
    $code = sprintf('EV-2026-%04d', $nextEv);
    $mime = mime_content_type($dest) ?: ($file['type'] ?? 'application/octet-stream');

    // Run immediate quality check via Python AI service (non-blocking if AI is offline)
    $qualityScore = null;
    $qualitySummary = null;
    $procStatus = 'uploaded';
    if ($evType === 'image') {
        $q = $ai->post('/vision/analyse', ['file_path' => $dest]);
        if ($q['ok']) {
            $qualityScore = $q['data']['image_quality_score'] ?? null;
            $qualitySummary = $q['data'];
            $procStatus = empty($q['data']['warnings']) ? 'processed' : 'quality_warning';
        }
    } elseif ($evType === 'audio') {
        $q = $ai->post('/audio/quality', ['file_path' => $dest]);
        if ($q['ok']) {
            $qualityScore = $q['data']['audio_quality_score'] ?? null;
            $qualitySummary = $q['data'];
            $procStatus = empty($q['data']['warnings']) ? 'processed' : 'quality_warning';
        }
    }

    $pdo->prepare(
        "INSERT INTO evidence_files (evidence_code, task_id, domain_id, uploaded_by, original_filename, stored_filename, storage_path, mime_type, file_size_bytes, evidence_type, source_label, processing_status, quality_score, quality_summary, sha256_hash)
         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )->execute([
        $code, $taskId, $task['domain_id'], $user['id'], $origName, $stored, $dest, $mime,
        filesize($dest), $evType, trim((string)($_POST['source_label'] ?? 'Field upload')),
        $procStatus, $qualityScore,
        $qualitySummary ? json_encode($qualitySummary, JSON_UNESCAPED_UNICODE) : null,
        hash_file('sha256', $dest),
    ]);
    $evId = (int)$pdo->lastInsertId();

    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, event_type, summary)
         VALUES (?, ?, 'user', 'evidence_uploaded', ?)"
    )->execute([$taskId, $user['id'], "Uploaded $evType evidence $code ($origName) — status: $procStatus"]);

    $auth->logAudit((int)$user['id'], 'evidence_uploaded', 'evidence', (string)$evId, ['code' => $code, 'type' => $evType]);
    json_out([
        'ok' => true,
        'evidence_id' => $evId,
        'evidence_code' => $code,
        'evidence_type' => $evType,
        'processing_status' => $procStatus,
        'quality_score' => $qualityScore,
        'quality_summary' => $qualitySummary,
    ], 201);
}

// Serve evidence file securely (auth required, never public URL)
if (preg_match('#^/api/evidence/(\d+)/file$#', $path, $m) && $method === 'GET') {
    require_auth($auth);
    $stmt = $pdo->prepare("SELECT original_filename, storage_path, mime_type FROM evidence_files WHERE id = ? LIMIT 1");
    $stmt->execute([(int)$m[1]]);
    $ev = $stmt->fetch();
    if (!$ev || !is_file($ev['storage_path'])) {
        json_out(['ok' => false, 'error' => 'Evidence file not found.'], 404);
    }
    header('Content-Type: ' . $ev['mime_type']);
    header('Content-Disposition: inline; filename="' . basename($ev['original_filename']) . '"');
    header('X-Content-Type-Options: nosniff');
    readfile($ev['storage_path']);
    exit;
}

// Confirm/edit extracted field
if (preg_match('#^/api/fields/(\d+)/confirm$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $fieldId = (int)$m[1];
    $b = read_json_body();
    $newVal = array_key_exists('value', $b) ? trim((string)$b['value']) : null;
    $status = $newVal !== null ? 'edited' : 'confirmed';

    if ($newVal !== null) {
        $pdo->prepare(
            "UPDATE extracted_fields SET extracted_value = ?, verification_status = ?, confidence_label = 'High', confirmed_by = ?, confirmed_at = NOW() WHERE id = ?"
        )->execute([$newVal, $status, $user['id'], $fieldId]);
    } else {
        $pdo->prepare(
            "UPDATE extracted_fields SET verification_status = 'confirmed', confirmed_by = ?, confirmed_at = NOW() WHERE id = ?"
        )->execute([$user['id'], $fieldId]);
    }
    $auth->logAudit((int)$user['id'], 'field_confirmed', 'extracted_field', (string)$fieldId, ['status' => $status]);
    json_out(['ok' => true]);
}

// ---------------- Tool-Calling Agent & LLM Status ----------------
if ($path === '/api/llm/status' && $method === 'GET') {
    require_auth($auth);
    $res = $ai->get('/llm/status');
    json_out($res['ok'] ? ['ok' => true, 'data' => $res['data']] : ['ok' => false, 'error' => $res['error']], $res['ok'] ? 200 : 503);
}

if (preg_match('#^/api/tasks/(\d+)/agent$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $b = read_json_body();
    $message = trim((string)($b['message'] ?? 'What is the next step?'));

    $tStmt = $pdo->prepare("SELECT t.*, d.slug AS domain_slug FROM tasks t JOIN domains d ON d.id=t.domain_id WHERE t.id = ? LIMIT 1");
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) json_out(['ok' => false, 'error' => 'Task not found.'], 404);

    $chk = $pdo->prepare("SELECT tc.item_code, tc.title, COALESCE(tcp.status,'pending') AS status FROM task_checklists tc LEFT JOIN task_checklist_progress tcp ON tcp.checklist_item_id=tc.id AND tcp.task_id=? WHERE tc.template_id=? ORDER BY tc.step_order");
    $chk->execute([$taskId, $task['template_id']]);
    $ev = $pdo->prepare("SELECT id, original_filename, evidence_type, processing_status FROM evidence_files WHERE task_id=?");
    $ev->execute([$taskId]);
    $issues = $pdo->prepare("SELECT issue_code, category, severity, description, suggested_action, status FROM unresolved_issues WHERE task_id=?");
    $issues->execute([$taskId]);
    $vrs = $pdo->prepare("SELECT rule_code, result, explanation FROM validation_results WHERE run_id=(SELECT MAX(id) FROM validation_runs WHERE task_id=?)");
    $vrs->execute([$taskId]);

    $resp = $ai->post('/agent/execute', [
        'message' => $message,
        'domain' => $task['domain_slug'],
        'task' => $task,
        'checklist' => $chk->fetchAll(),
        'evidence' => $ev->fetchAll(),
        'issues' => $issues->fetchAll(),
        'validation_results' => $vrs->fetchAll(),
        'conversation_history' => $b['history'] ?? [],
    ]);
    if (!$resp['ok']) json_out(['ok' => false, 'error' => $resp['error']], 503);

    $out = $resp['data'];
    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, summary)
         VALUES (?, ?, 'agent', 'ToolCallingAgent', ?, ?)"
    )->execute([$taskId, $user['id'], $out['refused'] ? 'authority_refusal' : 'agent_tool_run', "Tools: " . implode(', ', $out['selected_tools'] ?? []) . " ({$out['provider']})"]);
    $auth->logAudit((int)$user['id'], 'agent_tool_run', 'task', (string)$taskId, ['tools' => $out['selected_tools'] ?? [], 'provider' => $out['provider'] ?? '']);
    json_out(['ok' => true, 'agent' => $out]);
}

// Admin Knowledge Base Document Upload
if ($path === '/api/rag/upload' && $method === 'POST') {
    $user = require_auth($auth);
    require_role($user, ['admin']);
    $b = read_json_body();
    $res = $ai->post('/rag/documents/upload', [
        'domain' => (string)($b['domain'] ?? 'nursing'),
        'filename' => (string)($b['filename'] ?? 'sop_note.md'),
        'content' => (string)($b['content'] ?? ''),
    ]);
    if (!$res['ok']) json_out(['ok' => false, 'error' => $res['error']], 503);
    $auth->logAudit((int)$user['id'], 'rag_doc_uploaded', 'knowledge_base', (string)($b['domain'] ?? 'nursing'));
    json_out($res['data'], 201);
}

// ---------------- RAG Knowledge Base ----------------
if ($path === '/api/rag/documents' && $method === 'GET') {
    require_auth($auth);
    $domain = $_GET['domain'] ?? '';
    $res = $ai->get('/rag/documents' . ($domain ? '?domain=' . urlencode($domain) : ''));
    json_out($res['ok'] ? ['ok' => true, 'documents' => $res['data']['documents']] : ['ok' => false, 'error' => $res['error']], $res['ok'] ? 200 : 503);
}

if ($path === '/api/rag/query' && $method === 'POST') {
    $user = require_auth($auth);
    $b = read_json_body();
    $res = $ai->post('/rag/query', [
        'domain' => (string)($b['domain'] ?? 'nursing'),
        'query' => (string)($b['query'] ?? ''),
        'top_k' => (int)($b['top_k'] ?? 3),
    ]);
    if (!$res['ok']) {
        json_out(['ok' => false, 'error' => $res['error']], 503);
    }
    $auth->logAudit((int)$user['id'], 'rag_query', 'knowledge_base', (string)($b['domain'] ?? 'nursing'));
    json_out(['ok' => true, 'result' => $res['data']]);
}

// ---------------- Predictive Intelligence ----------------
if ($path === '/api/predictions' && $method === 'GET') {
    require_auth($auth);
    $rows = $pdo->query(
        "SELECT p.*, d.name AS domain_name, t.task_ref
         FROM prediction_records p
         JOIN domains d ON d.id = p.domain_id
         LEFT JOIN tasks t ON t.id = p.task_id
         ORDER BY p.created_at DESC
         LIMIT 50"
    )->fetchAll();
    $reminders = $pdo->query(
        "SELECT dr.*, d.name AS domain_name
         FROM domain_records dr
         JOIN domains d ON d.id = dr.domain_id
         WHERE dr.due_date IS NOT NULL
         ORDER BY dr.due_date ASC"
    )->fetchAll();
    json_out(['ok' => true, 'predictions' => $rows, 'scheduled_reminders' => $reminders]);
}

if ($path === '/api/predictions/run' && $method === 'POST') {
    $user = require_auth($auth);
    $b = read_json_body();
    $res = $ai->post('/prediction/run', [
        'missing_fields_count' => (int)($b['missing_fields_count'] ?? 0),
        'conflict_count' => (int)($b['conflict_count'] ?? 0),
        'quality_warnings_count' => (int)($b['quality_warnings_count'] ?? 0),
        'checklist_incomplete_ratio' => (float)($b['checklist_incomplete_ratio'] ?? 0),
        'has_uncertain_audio' => (bool)($b['has_uncertain_audio'] ?? false),
    ]);
    if (!$res['ok']) {
        json_out(['ok' => false, 'error' => $res['error']], 503);
    }
    $pr = $res['data'];
    $pdo->prepare(
        "INSERT INTO prediction_records (domain_id, task_id, category, record_kind, model_name, model_version, prediction_output, uncertainty_note, time_horizon, inputs_json, explanation_json, recommended_followup)
         VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )->execute([
        !empty($b['task_id']) ? (int)$b['task_id'] : null,
        $pr['category'], $pr['record_kind'], $pr['model_name'], $pr['model_version'],
        $pr['prediction_output'], $pr['uncertainty_note'], $pr['time_horizon'],
        json_encode($pr['inputs_used']), json_encode($pr['explanation']), $pr['recommended_followup'],
    ]);
    json_out(['ok' => true, 'prediction' => $pr]);
}

// ---------------- Escalations & Review ----------------
if ($path === '/api/escalations' && $method === 'GET') {
    require_auth($auth);
    $rows = $pdo->query(
        "SELECT e.*, t.task_ref, t.title AS task_title, t.subject_ref, d.name AS domain_name,
                u1.full_name AS raised_by_name, u2.full_name AS reviewer_name
         FROM escalations e
         JOIN tasks t ON t.id = e.task_id
         JOIN domains d ON d.id = t.domain_id
         JOIN users u1 ON u1.id = e.raised_by
         LEFT JOIN users u2 ON u2.id = e.assigned_reviewer_id
         ORDER BY e.created_at DESC"
    )->fetchAll();
    json_out(['ok' => true, 'escalations' => $rows]);
}

if ($path === '/api/escalations' && $method === 'POST') {
    $user = require_auth($auth);
    $b = read_json_body();
    $taskId = (int)($b['task_id'] ?? 0);
    $reason = trim((string)($b['reason'] ?? ''));
    $question = trim((string)($b['question_for_reviewer'] ?? ''));
    if ($taskId <= 0 || $reason === '' || $question === '') {
        json_out(['ok' => false, 'error' => 'task_id, reason, and question_for_reviewer are required.'], 422);
    }
    $n = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM escalations")->fetchColumn();
    $code = sprintf('ESC-2026-%04d', $n);

    // Assign to first reviewer role user
    $revId = $pdo->query(
        "SELECT u.id FROM users u JOIN user_roles ur ON ur.user_id = u.id JOIN roles r ON r.id = ur.role_id WHERE r.slug = 'reviewer' LIMIT 1"
    )->fetchColumn() ?: null;

    $pdo->prepare(
        "INSERT INTO escalations (escalation_code, task_id, raised_by, assigned_reviewer_id, reason, question_for_reviewer, status)
         VALUES (?, ?, ?, ?, ?, ?, 'open')"
    )->execute([$code, $taskId, $user['id'], $revId, $reason, $question]);

    $pdo->prepare("UPDATE tasks SET status = 'Escalated' WHERE id = ?")->execute([$taskId]);
    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, event_type, to_status, summary)
         VALUES (?, ?, 'user', 'escalated', 'Escalated', ?)"
    )->execute([$taskId, $user['id'], "Raised escalation $code: $reason"]);

    if ($revId) {
        $pdo->prepare(
            "INSERT INTO notifications (user_id, task_id, severity, title, message) VALUES (?, ?, 'warning', ?, ?)"
        )->execute([$revId, $taskId, "Escalation Assigned: $code", $question]);
    }
    $auth->logAudit((int)$user['id'], 'escalation_created', 'escalation', $code, ['task_id' => $taskId]);
    json_out(['ok' => true, 'escalation_code' => $code], 201);
}

if (preg_match('#^/api/escalations/(\d+)/review$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    require_role($user, ['reviewer', 'admin']);
    $escId = (int)$m[1];
    $b = read_json_body();
    $allowed = ['under_review', 'clarified', 'returned_for_correction', 'closed'];
    $status = in_array($b['status'] ?? '', $allowed, true) ? $b['status'] : 'clarified';
    $comment = trim((string)($b['reviewer_comment'] ?? ''));

    $eStmt = $pdo->prepare("SELECT * FROM escalations WHERE id = ? LIMIT 1");
    $eStmt->execute([$escId]);
    $esc = $eStmt->fetch();
    if (!$esc) {
        json_out(['ok' => false, 'error' => 'Escalation not found.'], 404);
    }

    $pdo->prepare(
        "UPDATE escalations SET status = ?, reviewer_comment = ?, assigned_reviewer_id = ?, reviewed_at = NOW() WHERE id = ?"
    )->execute([$status, $comment, $user['id'], $escId]);

    $taskStatus = match ($status) {
        'returned_for_correction' => 'Returned for Correction',
        'clarified', 'closed' => 'Ready for Review',
        default => 'Under Review',
    };
    $pdo->prepare("UPDATE tasks SET status = ? WHERE id = ?")->execute([$taskStatus, $esc['task_id']]);
    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, event_type, to_status, summary)
         VALUES (?, ?, 'user', 'reviewer_action', ?, ?)"
    )->execute([$esc['task_id'], $user['id'], $taskStatus, "Reviewer marked {$esc['escalation_code']} as $status: $comment"]);

    $auth->logAudit((int)$user['id'], 'escalation_reviewed', 'escalation', $esc['escalation_code'], ['status' => $status]);
    json_out(['ok' => true, 'task_status' => $taskStatus]);
}

// ---------------- Reports & PDF Dossier ----------------
if ($path === '/api/reports' && $method === 'GET') {
    require_auth($auth);
    $rows = $pdo->query(
        "SELECT r.id, r.report_code, r.task_id, r.final_status, r.format, r.created_at, t.task_ref, t.title, u.full_name AS generated_by_name
         FROM generated_reports r
         JOIN tasks t ON t.id = r.task_id
         JOIN users u ON u.id = r.generated_by
         ORDER BY r.created_at DESC"
    )->fetchAll();
    json_out(['ok' => true, 'reports' => $rows]);
}

if (preg_match('#^/api/tasks/(\d+)/report$#', $path, $m) && $method === 'POST') {
    $user = require_auth($auth);
    $taskId = (int)$m[1];
    $tStmt = $pdo->prepare(
        "SELECT t.*, d.name AS domain_name, u.full_name AS worker_name
         FROM tasks t JOIN domains d ON d.id = t.domain_id LEFT JOIN users u ON u.id = t.assigned_to
         WHERE t.id = ? LIMIT 1"
    );
    $tStmt->execute([$taskId]);
    $task = $tStmt->fetch();
    if (!$task) {
        json_out(['ok' => false, 'error' => 'Task not found.'], 404);
    }

    $chk = $pdo->prepare(
        "SELECT tc.item_code, tc.title, tc.required_evidence_type, COALESCE(tcp.status,'pending') AS status, tcp.worker_note
         FROM task_checklists tc LEFT JOIN task_checklist_progress tcp ON tcp.checklist_item_id = tc.id AND tcp.task_id = ?
         WHERE tc.template_id = ? ORDER BY tc.step_order"
    );
    $chk->execute([$taskId, $task['template_id']]);

    $ev = $pdo->prepare("SELECT evidence_code, evidence_type, original_filename, quality_score, processing_status, verification_status FROM evidence_files WHERE task_id = ?");
    $ev->execute([$taskId]);
    $fields = $pdo->prepare("SELECT field_key, field_label, extracted_value, source_location, confidence_label, verification_status FROM extracted_fields WHERE task_id = ?");
    $fields->execute([$taskId]);
    $vrs = $pdo->prepare("SELECT rule_code, rule_name, result, explanation FROM validation_results WHERE run_id = (SELECT MAX(id) FROM validation_runs WHERE task_id = ?)");
    $vrs->execute([$taskId]);
    $issues = $pdo->prepare("SELECT issue_code, category, severity, description, status FROM unresolved_issues WHERE task_id = ?");
    $issues->execute([$taskId]);
    $esc = $pdo->prepare("SELECT escalation_code, question_for_reviewer, status, reviewer_comment FROM escalations WHERE task_id = ?");
    $esc->execute([$taskId]);
    $wf = $pdo->prepare("SELECT created_at, actor_type, agent_name, event_type, summary FROM workflow_events WHERE task_id = ? ORDER BY created_at DESC LIMIT 25");
    $wf->execute([$taskId]);

    $n = (int)$pdo->query("SELECT COALESCE(MAX(id), 0) + 1 FROM generated_reports")->fetchColumn();
    $code = sprintf('RPT-2026-%04d', $n);
    $payload = [
        'report_code' => $code,
        'final_status' => $task['status'],
        'task' => $task,
        'checklist' => $chk->fetchAll(),
        'evidence' => $ev->fetchAll(),
        'extracted_fields' => $fields->fetchAll(),
        'validation_results' => $vrs->fetchAll(),
        'issues' => $issues->fetchAll(),
        'escalations' => $esc->fetchAll(),
        'workflow_events' => $wf->fetchAll(),
    ];

    $repDir = $cfg['storage_dir'] . '/reports';
    if (!is_dir($repDir)) {
        mkdir($repDir, 0775, true);
    }
    $outPath = $repDir . '/' . $code . '.pdf';
    $pdfRes = $ai->post('/report/pdf', ['output_path' => $outPath, 'payload' => $payload]);
    $format = $pdfRes['ok'] ? 'pdf' : 'json';
    $storedPath = $pdfRes['ok'] ? $outPath : null;

    $pdo->prepare(
        "INSERT INTO generated_reports (report_code, task_id, generated_by, final_status, format, storage_path, snapshot_json)
         VALUES (?, ?, ?, ?, ?, ?, ?)"
    )->execute([$code, $taskId, $user['id'], $task['status'], $format, $storedPath, json_encode($payload, JSON_UNESCAPED_UNICODE)]);
    $repId = (int)$pdo->lastInsertId();

    $pdo->prepare(
        "INSERT INTO workflow_events (task_id, actor_id, actor_type, agent_name, event_type, summary)
         VALUES (?, ?, 'agent', 'ReportingAgent', 'dossier_generated', ?)"
    )->execute([$taskId, $user['id'], "Generated quality dossier $code ($format)"]);

    $auth->logAudit((int)$user['id'], 'report_generated', 'report', $code, ['format' => $format]);
    json_out([
        'ok' => true,
        'report_id' => $repId,
        'report_code' => $code,
        'format' => $format,
        'pdf_warning' => $pdfRes['ok'] ? null : ($pdfRes['error'] ?? 'PDF service unavailable; JSON snapshot saved.'),
    ], 201);
}

if (preg_match('#^/api/reports/(\d+)/download$#', $path, $m) && $method === 'GET') {
    require_auth($auth);
    $stmt = $pdo->prepare("SELECT * FROM generated_reports WHERE id = ? LIMIT 1");
    $stmt->execute([(int)$m[1]]);
    $rep = $stmt->fetch();
    if (!$rep) {
        json_out(['ok' => false, 'error' => 'Report not found.'], 404);
    }
    if ($rep['format'] === 'pdf' && $rep['storage_path'] && is_file($rep['storage_path'])) {
        header('Content-Type: application/pdf');
        header('Content-Disposition: attachment; filename="' . $rep['report_code'] . '.pdf"');
        readfile($rep['storage_path']);
        exit;
    }
    header('Content-Type: application/json');
    header('Content-Disposition: attachment; filename="' . $rep['report_code'] . '.json"');
    echo $rep['snapshot_json'] ?? '{}';
    exit;
}

// ---------------- Multi-domain Records (Agri / Vet / Healthcare) ----------------
if ($path === '/api/domain-records' && $method === 'GET') {
    require_auth($auth);
    $slug = trim((string)($_GET['domain'] ?? ''));
    $sql = "SELECT dr.*, d.slug AS domain_slug, d.name AS domain_name FROM domain_records dr JOIN domains d ON d.id = dr.domain_id";
    $params = [];
    if ($slug !== '') {
        $sql .= " WHERE d.slug = ?";
        $params[] = $slug;
    }
    $sql .= " ORDER BY dr.created_at DESC";
    $stmt = $pdo->prepare($sql);
    $stmt->execute($params);
    json_out(['ok' => true, 'records' => $stmt->fetchAll()]);
}

// ---------------- Notifications, Users & Audit Logs ----------------
if ($path === '/api/notifications' && $method === 'GET') {
    $user = require_auth($auth);
    $stmt = $pdo->prepare("SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50");
    $stmt->execute([$user['id']]);
    json_out(['ok' => true, 'notifications' => $stmt->fetchAll()]);
}

if ($path === '/api/users' && $method === 'GET') {
    $user = require_auth($auth);
    require_role($user, ['admin']);
    $rows = $pdo->query(
        "SELECT u.id, u.full_name, u.email, u.employee_id, u.department, u.is_active, u.last_login_at,
                GROUP_CONCAT(r.name) AS role_names
         FROM users u
         LEFT JOIN user_roles ur ON ur.user_id = u.id
         LEFT JOIN roles r ON r.id = ur.role_id
         GROUP BY u.id ORDER BY u.id"
    )->fetchAll();
    json_out(['ok' => true, 'users' => $rows]);
}

if ($path === '/api/audit-logs' && $method === 'GET') {
    $user = require_auth($auth);
    require_role($user, ['admin', 'reviewer']);
    $rows = $pdo->query(
        "SELECT a.*, u.full_name AS user_name, u.email
         FROM audit_logs a LEFT JOIN users u ON u.id = a.user_id
         ORDER BY a.created_at DESC LIMIT 100"
    )->fetchAll();
    json_out(['ok' => true, 'logs' => $rows]);
}

json_out(['ok' => false, 'error' => "API endpoint not found: $method $path"], 404);
