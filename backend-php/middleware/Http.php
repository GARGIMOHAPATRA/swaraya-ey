<?php
declare(strict_types=1);

/**
 * Helper utilities for JSON responses, bearer tokens, and safe request parsing.
 */
function json_out(mixed $data, int $status = 200): never
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    header('X-Content-Type-Options: nosniff');
    echo json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

function read_json_body(): array
{
    $raw = file_get_contents('php://input');
    if (!$raw) {
        return [];
    }
    $decoded = json_decode($raw, true);
    return is_array($decoded) ? $decoded : [];
}

function bearer_token(): ?string
{
    $hdr = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
    if (preg_match('/^Bearer\s+(.+)$/i', trim($hdr), $m)) {
        return trim($m[1]);
    }
    if (!empty($_GET['token'])) {
        return trim((string)$_GET['token']);
    }
    return null;
}

function require_auth(AuthService $auth): array
{
    $user = $auth->getUserByToken(bearer_token());
    if (!$user) {
        json_out(['ok' => false, 'error' => 'Authentication required. Please sign in.'], 401);
    }
    return $user;
}

function require_role(array $user, array $allowed): void
{
    if (!AuthService::hasRole($user, $allowed)) {
        json_out(['ok' => false, 'error' => 'Access denied for your role.'], 403);
    }
}
