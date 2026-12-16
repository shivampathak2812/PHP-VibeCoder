<?php

declare(strict_types=1);

// Shared setup for every page: session, site content, database, helpers.

if (session_status() === PHP_SESSION_NONE) {
    session_start();
}

require_once __DIR__ . '/../src/Database.php';
require_once __DIR__ . '/icons.php';

function site(): array
{
    static $site = null;

    if ($site === null) {
        $json = @file_get_contents(__DIR__ . '/../config/site.json');
        $site = json_decode((string) $json, true) ?: [];
    }

    return $site;
}

/** Value from site.json by dotted path, e.g. s('brand.name'). */
function s(string $path, mixed $default = ''): mixed
{
    $value = site();

    foreach (explode('.', $path) as $key) {
        if (!is_array($value) || !array_key_exists($key, $value)) {
            return $default;
        }
        $value = $value[$key];
    }

    return $value ?? $default;
}

function e(mixed $value): string
{
    return htmlspecialchars((string) ($value ?? ''), ENT_QUOTES, 'UTF-8');
}

function color(string $value, string $fallback): string
{
    return preg_match('/^#[0-9a-fA-F]{6}$/', $value) ? $value : $fallback;
}

function csrf_token(): string
{
    if (empty($_SESSION['csrf_token'])) {
        $_SESSION['csrf_token'] = bin2hex(random_bytes(32));
    }

    return $_SESSION['csrf_token'];
}

function csrf_field(): string
{
    return '<input type="hidden" name="csrf_token" value="' . e(csrf_token()) . '">';
}

function csrf_valid(): bool
{
    return hash_equals($_SESSION['csrf_token'] ?? '', (string) ($_POST['csrf_token'] ?? ''));
}

function db(): ?PDO
{
    try {
        return Database::connection();
    } catch (PDOException $e) {
        error_log($e->getMessage());
        return null;
    }
}

/** JSON column (list or key/value pairs) -> PHP array. */
function json_list(?string $value): array
{
    $data = json_decode((string) $value, true);

    return is_array($data) ? $data : [];
}

function categories(): array
{
    $pdo = db();

    if (!$pdo) {
        return [];
    }

    return $pdo->query('SELECT * FROM categories ORDER BY sort_order, name')->fetchAll();
}

function products(array $filter = []): array
{
    $pdo = db();

    if (!$pdo) {
        return [];
    }

    $sql = 'SELECT p.*, c.name AS category_name, c.slug AS category_slug, c.icon AS category_icon
            FROM products p LEFT JOIN categories c ON c.id = p.category_id
            WHERE p.is_active = 1';
    $params = [];

    if (!empty($filter['category'])) {
        $sql .= ' AND c.slug = :category';
        $params[':category'] = $filter['category'];
    }

    if (!empty($filter['q'])) {
        $sql .= ' AND (p.name LIKE :q1 OR p.tagline LIKE :q2 OR p.description LIKE :q3)';
        $like = '%' . $filter['q'] . '%';
        $params[':q1'] = $like;
        $params[':q2'] = $like;
        $params[':q3'] = $like;
    }

    if (!empty($filter['featured'])) {
        $sql .= ' AND p.is_featured = 1';
    }

    $sql .= ' ORDER BY p.sort_order, p.name';

    if (!empty($filter['limit'])) {
        $sql .= ' LIMIT ' . (int) $filter['limit'];
    }

    $stmt = $pdo->prepare($sql);
    $stmt->execute($params);

    return $stmt->fetchAll();
}

function product_by_slug(string $slug): ?array
{
    $pdo = db();

    if (!$pdo) {
        return null;
    }

    $stmt = $pdo->prepare(
        'SELECT p.*, c.name AS category_name, c.slug AS category_slug, c.icon AS category_icon
         FROM products p LEFT JOIN categories c ON c.id = p.category_id
         WHERE p.slug = :slug AND p.is_active = 1 LIMIT 1'
    );
    $stmt->execute([':slug' => $slug]);

    return $stmt->fetch() ?: null;
}

function db_error_box(): string
{
    return '<div class="alert alert-error">Could not connect to the database. '
        . 'Start MySQL in the XAMPP Control Panel and reload this page.</div>';
}

function is_admin(): bool
{
    return !empty($_SESSION['admin_id']);
}

function require_admin(): void
{
    if (!is_admin()) {
        header('Location: login.php');
        exit;
    }
}

function slugify(string $text): string
{
    $slug = strtolower(trim((string) preg_replace('/[^A-Za-z0-9]+/', '-', $text), '-'));

    return $slug !== '' ? $slug : 'item-' . bin2hex(random_bytes(3));
}

/** "Key: Value" lines -> [[key, value], ...] */
function parse_pairs(string $text): array
{
    $pairs = [];

    foreach (preg_split('/\R/', $text) as $line) {
        $line = trim($line);
        if ($line === '') {
            continue;
        }
        [$key, $value] = array_pad(explode(':', $line, 2), 2, '');
        $pairs[] = [trim($key), trim($value)];
    }

    return $pairs;
}

function parse_lines(string $text): array
{
    return array_values(array_filter(array_map('trim', preg_split('/\R/', $text)), 'strlen'));
}
