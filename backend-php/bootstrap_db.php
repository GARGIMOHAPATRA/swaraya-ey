<?php
declare(strict_types=1);

/**
 * One-time CLI bootstrap script:
 * 1) Applies database/schema.sql and database/seed.sql
 * 2) Sets verified PHP 8.2 bcrypt password hash ('Saarthi@2026') for seeded demo accounts.
 */

$cfg = require __DIR__ . '/config/app.php';
$db = $cfg['db'];

$pdo = new PDO(
    sprintf('mysql:host=%s;port=%s;charset=utf8mb4', $db['host'], $db['port']),
    $db['user'],
    $db['pass'],
    [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION]
);

$schema = file_get_contents($cfg['root_dir'] . '/database/schema.sql');
$seed = file_get_contents($cfg['root_dir'] . '/database/seed.sql');

$pdo->exec($schema);
$pdo->exec($seed);

$hash = password_hash('Saarthi@2026', PASSWORD_BCRYPT);
$stmt = $pdo->prepare("UPDATE saarthi_ai.users SET password_hash = ? WHERE email LIKE '%@saarthi.demo'");
$stmt->execute([$hash]);

echo "SAARTHI AI database initialized successfully! Demo login password: Saarthi@2026\n";
