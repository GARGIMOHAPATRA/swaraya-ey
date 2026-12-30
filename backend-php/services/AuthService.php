<?php
declare(strict_types=1);

final class AuthService
{
    public function __construct(private PDO $pdo) {}

    public function getUserByToken(?string $rawToken): ?array
    {
        if (!$rawToken) {
            return null;
        }
        $hash = hash('sha256', $rawToken);
        $stmt = $this->pdo->prepare(
            "SELECT u.id, u.full_name, u.email, u.employee_id, u.department, u.is_active,
                    GROUP_CONCAT(r.slug) AS role_slugs,
                    GROUP_CONCAT(r.name) AS role_names
             FROM user_sessions s
             INNER JOIN users u ON u.id = s.user_id
             LEFT JOIN user_roles ur ON ur.user_id = u.id
             LEFT JOIN roles r ON r.id = ur.role_id
             WHERE s.token_hash = ? AND s.expires_at > NOW() AND u.is_active = 1
             GROUP BY u.id
             LIMIT 1"
        );
        $stmt->execute([$hash]);
        $row = $stmt->fetch();
        if (!$row) {
            return null;
        }
        $row['roles'] = $row['role_slugs'] ? explode(',', $row['role_slugs']) : [];
        $row['role_labels'] = $row['role_names'] ? explode(',', $row['role_names']) : [];
        unset($row['role_slugs'], $row['role_names']);
        return $row;
    }

    public function login(string $email, string $password): ?array
    {
        $stmt = $this->pdo->prepare("SELECT * FROM users WHERE email = ? AND is_active = 1 LIMIT 1");
        $stmt->execute([strtolower(trim($email))]);
        $user = $stmt->fetch();
        if (!$user || !password_verify($password, $user['password_hash'])) {
            return null;
        }

        $token = bin2hex(random_bytes(32));
        $hash = hash('sha256', $token);
        $ins = $this->pdo->prepare(
            "INSERT INTO user_sessions (user_id, token_hash, expires_at, ip_address, user_agent)
             VALUES (?, ?, DATE_ADD(NOW(), INTERVAL 24 HOUR), ?, ?)"
        );
        $ins->execute([
            $user['id'],
            $hash,
            $_SERVER['REMOTE_ADDR'] ?? null,
            substr($_SERVER['HTTP_USER_AGENT'] ?? '', 0, 250),
        ]);
        $this->pdo->prepare("UPDATE users SET last_login_at = NOW() WHERE id = ?")->execute([$user['id']]);

        $profile = $this->getUserByToken($token);
        return ['token' => $token, 'user' => $profile];
    }

    public function register(string $fullName, string $email, string $password, string $roleSlug = 'worker'): array
    {
        $allowedRoles = ['worker', 'healthcare', 'agriculture', 'veterinary'];
        if (!in_array($roleSlug, $allowedRoles, true)) {
            $roleSlug = 'worker';
        }
        $email = strtolower(trim($email));
        $chk = $this->pdo->prepare("SELECT id FROM users WHERE email = ? LIMIT 1");
        $chk->execute([$email]);
        if ($chk->fetch()) {
            return ['ok' => false, 'error' => 'An account with this email already exists.'];
        }
        $hash = password_hash($password, PASSWORD_BCRYPT);
        $ins = $this->pdo->prepare(
            "INSERT INTO users (full_name, email, password_hash, department) VALUES (?, ?, ?, ?)"
        );
        $ins->execute([trim($fullName), $email, $hash, ucfirst($roleSlug)]);
        $uid = (int)$this->pdo->lastInsertId();

        $rStmt = $this->pdo->prepare("SELECT id FROM roles WHERE slug = ? LIMIT 1");
        $rStmt->execute([$roleSlug]);
        $role = $rStmt->fetch();
        if ($role) {
            $this->pdo->prepare("INSERT INTO user_roles (user_id, role_id) VALUES (?, ?)")->execute([$uid, $role['id']]);
        }
        return ['ok' => true, 'user_id' => $uid];
    }

    public function logout(?string $rawToken): void
    {
        if (!$rawToken) {
            return;
        }
        $hash = hash('sha256', $rawToken);
        $this->pdo->prepare("DELETE FROM user_sessions WHERE token_hash = ?")->execute([$hash]);
    }

    public static function hasRole(array $user, array $allowed): bool
    {
        foreach ($user['roles'] ?? [] as $role) {
            if (in_array($role, $allowed, true)) {
                return true;
            }
        }
        return false;
    }

    public function logAudit(?int $userId, string $action, ?string $entityType = null, ?string $entityId = null, array $details = []): void
    {
        try {
            $stmt = $this->pdo->prepare(
                "INSERT INTO audit_logs (user_id, action, entity_type, entity_id, ip_address, details_json)
                 VALUES (?, ?, ?, ?, ?, ?)"
            );
            $stmt->execute([
                $userId,
                $action,
                $entityType,
                $entityId,
                $_SERVER['REMOTE_ADDR'] ?? null,
                $details ? json_encode($details, JSON_UNESCAPED_UNICODE) : null,
            ]);
        } catch (Throwable) {
            // Never crash primary request on audit write failure
        }
    }
}
