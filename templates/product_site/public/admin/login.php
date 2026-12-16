<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

if (is_admin()) {
    header('Location: index.php');
    exit;
}

$pdo = db();
$error = '';
$email = trim((string) ($_POST['email'] ?? ''));
$hasAdmin = $pdo ? (int) $pdo->query('SELECT COUNT(*) FROM admins')->fetchColumn() > 0 : true;

if ($pdo && $_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!csrf_valid()) {
        $error = 'Your session expired. Please try again.';
    } else {
        $stmt = $pdo->prepare('SELECT * FROM admins WHERE email = :email LIMIT 1');
        $stmt->execute([':email' => $email]);
        $admin = $stmt->fetch();

        if ($admin && password_verify((string) ($_POST['password'] ?? ''), $admin['password_hash'])) {
            session_regenerate_id(true);
            $_SESSION['admin_id'] = (int) $admin['id'];
            $_SESSION['admin_name'] = $admin['name'];
            header('Location: index.php');
            exit;
        }

        $error = 'Wrong email or password.';
    }
}

$flash = admin_flash();
admin_header('Sign in');
?>
<div class="auth-card">
    <span class="brand-mark brand-mark-xl"><?= e(s('brand.short')) ?></span>
    <h1>Admin sign in</h1>
    <p class="muted"><?= e(s('brand.name')) ?> website administration</p>
    <?php if (!$pdo): ?><?= db_error_box() ?><?php endif; ?>
    <?php if ($flash): ?><div class="alert alert-success"><?= e($flash) ?></div><?php endif; ?>
    <?php if ($error): ?><div class="alert alert-error"><?= e($error) ?></div><?php endif; ?>
    <?php if (!$hasAdmin): ?>
        <div class="alert alert-info">No admin account yet. <a href="setup.php">Create one</a>.</div>
    <?php endif; ?>
    <form method="post" class="form">
        <?= csrf_field() ?>
        <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" value="<?= e($email) ?>" required autocomplete="username"></div>
        <div class="field"><label for="password">Password</label><input id="password" name="password" type="password" required autocomplete="current-password"></div>
        <button class="btn btn-primary btn-block" type="submit">Sign in</button>
    </form>
    <p class="hint"><a href="../index.php">&larr; Back to website</a></p>
</div>
<?php admin_footer(); ?>
