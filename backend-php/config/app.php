<?php
declare(strict_types=1);

/**
 * Loads .env values (if present) and returns central configuration array.
 */
function saarthi_load_env(string $envPath): void
{
    if (!is_file($envPath)) {
        return;
    }
    $lines = file($envPath, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
    if (!$lines) {
        return;
    }
    foreach ($lines as $line) {
        $line = trim($line);
        if ($line === '' || str_starts_with($line, '#')) {
            continue;
        }
        $pos = strpos($line, '=');
        if ($pos === false) {
            continue;
        }
        $key = trim(substr($line, 0, $pos));
        $val = trim(substr($line, $pos + 1));
        $val = trim($val, "\"'");
        if (getenv($key) === false) {
            putenv("$key=$val");
            $_ENV[$key] = $val;
        }
    }
}

$rootDir = dirname(__DIR__, 2);
saarthi_load_env($rootDir . '/.env');

return [
    'root_dir' => $rootDir,
    'storage_dir' => $rootDir . '/' . (getenv('STORAGE_ROOT') ?: 'storage'),
    'db' => [
        'host' => getenv('DB_HOST') ?: '127.0.0.1',
        'port' => getenv('DB_PORT') ?: '3306',
        'name' => getenv('DB_NAME') ?: 'saarthi_ai',
        'user' => getenv('DB_USER') ?: 'root',
        'pass' => getenv('DB_PASS') !== false ? getenv('DB_PASS') : '',
    ],
    'python_ai' => [
        'url' => rtrim(getenv('PYTHON_AI_URL') ?: 'http://127.0.0.1:8001', '/'),
        'key' => getenv('PYTHON_AI_KEY') ?: 'saarthi-internal-dev-key-change-me',
        'timeout' => 45,
    ],
    'upload_max_bytes' => (int)(getenv('UPLOAD_MAX_BYTES') ?: 15728640),
];
