<?php

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';

function admin_header(string $title, string $active = ''): void
{
    $primary = color((string) s('brand.primary_color'), '#2563eb');
    $accent = color((string) s('brand.accent_color'), '#06b6d4');
    $links = [
        'dashboard' => ['Dashboard', 'index.php', 'chart'],
        'products'  => ['Products', 'products.php', 'box'],
        'inquiries' => ['Inquiries', 'inquiries.php', 'mail'],
    ];
    ?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="robots" content="noindex">
    <title><?= e($title) ?> | <?= e(s('brand.name')) ?> Admin</title>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap">
    <link rel="stylesheet" href="../assets/css/site.css">
    <style>:root { --brand: <?= $primary ?>; --accent: <?= $accent ?>; }</style>
</head>
<body class="admin-body">
<?php if (is_admin()): ?>
<div class="admin-shell">
    <aside class="admin-side">
        <a class="brand brand-light" href="index.php"><span class="brand-mark"><?= e(s('brand.short')) ?></span><span class="brand-text">Admin</span></a>
        <nav>
            <?php foreach ($links as $key => [$label, $href, $iconName]): ?>
            <a class="<?= $active === $key ? 'active' : '' ?>" href="<?= $href ?>"><?= icon($iconName, 'icon-sm') ?><?= e($label) ?></a>
            <?php endforeach; ?>
            <a href="../index.php" target="_blank" rel="noopener"><?= icon('globe', 'icon-sm') ?>View website</a>
            <a href="logout.php"><?= icon('lock', 'icon-sm') ?>Log out</a>
        </nav>
    </aside>
    <main class="admin-main" id="main">
        <div class="admin-top"><h1><?= e($title) ?></h1><span class="muted">Signed in as <?= e($_SESSION['admin_name'] ?? '') ?></span></div>
<?php else: ?>
<main class="auth-wrap" id="main">
<?php endif; ?>
    <?php
}

function admin_footer(): void
{
    ?>
    </main>
<?php if (is_admin()): ?>
</div>
<?php endif; ?>
</body>
</html>
    <?php
}

function admin_flash(?string $message = null): ?string
{
    if ($message !== null) {
        $_SESSION['flash'] = $message;
        return null;
    }

    $value = $_SESSION['flash'] ?? null;
    unset($_SESSION['flash']);

    return $value;
}
