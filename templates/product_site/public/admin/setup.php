<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

// Creates the first admin account. Refuses to run once an admin exists.

$pdo = db();
$errors = [];
$hasAdmin = $pdo ? (int) $pdo->query('SELECT COUNT(*) FROM admins')->fetchColumn() > 0 : false;
$name = trim((string) ($_POST['name'] ?? ''));
$email = trim((string) ($_POST['email'] ?? ''));

if ($pdo && !$hasAdmin && $_SERVER['REQUEST_METHOD'] === 'POST') {
    $password = (string) ($_POST['password'] ?? '');

    if (!csrf_valid()) {
        $errors[] = 'Your session expired. Please try again.';
    }
    if (mb_strlen($name) < 2) {
        $errors[] = 'Please enter your name.';
    }
    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        $errors[] = 'Please enter a valid email address.';
    }
    if (strlen($password) < 8) {
        $errors[] = 'The password must have at least 8 characters.';
    }

    if (!$errors) {
        $stmt = $pdo->prepare('INSERT INTO admins (name, email, password_hash) VALUES (:name, :email, :hash)');
        $stmt->execute([':name' => $name, ':email' => $email, ':hash' => password_hash($password, PASSWORD_DEFAULT)]);
        admin_flash('Admin account created. Please sign in.');
        header('Location: login.php');
        exit;
    }
}

admin_header('Create admin account');
?>
<div class="auth-card">
    <span class="brand-mark brand-mark-xl"><?= e(s('brand.short')) ?></span>
    <h1>Create admin account</h1>
    <?php if (!$pdo): ?>
        <?= db_error_box() ?>
    <?php elseif ($hasAdmin): ?>
        <p class="muted">An admin account already exists.</p>
        <a class="btn btn-primary btn-block" href="login.php">Go to sign in</a>
    <?php else: ?>
        <p class="muted">Run this once to create the account that manages products and inquiries.</p>
        <?php if ($errors): ?><div class="alert alert-error"><?php foreach ($errors as $error): ?><div><?= e($error) ?></div><?php endforeach; ?></div><?php endif; ?>
        <form method="post" class="form">
            <?= csrf_field() ?>
            <div class="field"><label for="name">Name</label><input id="name" name="name" value="<?= e($name) ?>" required></div>
            <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" value="<?= e($email) ?>" required></div>
            <div class="field"><label for="password">Password (min. 8 characters)</label><input id="password" name="password" type="password" required minlength="8"></div>
            <button class="btn btn-primary btn-block" type="submit">Create account</button>
        </form>
    <?php endif; ?>
</div>
<?php admin_footer(); ?>
