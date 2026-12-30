<?php
declare(strict_types=1);

/**
 * Built-in PHP server router.
 * Run with: php -S 127.0.0.1:8080 backend-php/router.php
 * Serves /api/* via backend-php/routes/api.php and static frontend files from frontend/.
 */

$uri = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH) ?: '/';

if (str_starts_with($uri, '/api/')) {
    require __DIR__ . '/routes/api.php';
    exit;
}

$frontendRoot = dirname(__DIR__) . '/frontend';
$target = realpath($frontendRoot . $uri);

if ($target !== false && str_starts_with($target, realpath($frontendRoot)) && is_file($target)) {
    $ext = strtolower(pathinfo($target, PATHINFO_EXTENSION));
    $mimes = [
        'html' => 'text/html; charset=utf-8',
        'css' => 'text/css; charset=utf-8',
        'js' => 'application/javascript; charset=utf-8',
        'json' => 'application/json; charset=utf-8',
        'svg' => 'image/svg+xml',
        'png' => 'image/png',
        'jpg' => 'image/jpeg',
        'jpeg' => 'image/jpeg',
        'ico' => 'image/x-icon',
        'woff' => 'font/woff',
        'woff2' => 'font/woff2',
    ];
    header('Content-Type: ' . ($mimes[$ext] ?? 'application/octet-stream'));
    readfile($target);
    exit;
}

// SPA fallback
header('Content-Type: text/html; charset=utf-8');
readfile($frontendRoot . '/index.html');
