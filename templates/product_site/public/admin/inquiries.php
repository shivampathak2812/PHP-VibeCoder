<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

require_admin();

$pdo = db();
$statuses = ['new', 'contacted', 'closed'];

if ($pdo && $_SERVER['REQUEST_METHOD'] === 'POST' && csrf_valid()) {
    $id = (int) ($_POST['id'] ?? 0);
    $action = (string) ($_POST['action'] ?? '');

    if ($action === 'delete') {
        $pdo->prepare('DELETE FROM inquiries WHERE id = :id')->execute([':id' => $id]);
        admin_flash('Inquiry deleted.');
    } elseif (in_array($action, $statuses, true)) {
        $pdo->prepare('UPDATE inquiries SET status = :status WHERE id = :id')->execute([':status' => $action, ':id' => $id]);
        admin_flash('Inquiry marked as ' . $action . '.');
    }

    header('Location: inquiries.php');
    exit;
}

$filter = in_array($_GET['status'] ?? '', $statuses, true) ? $_GET['status'] : '';
$rows = [];

if ($pdo) {
    if ($filter !== '') {
        $stmt = $pdo->prepare('SELECT * FROM inquiries WHERE status = :status ORDER BY created_at DESC, id DESC');
        $stmt->execute([':status' => $filter]);
        $rows = $stmt->fetchAll();
    } else {
        $rows = $pdo->query('SELECT * FROM inquiries ORDER BY created_at DESC, id DESC')->fetchAll();
    }
}

$flash = admin_flash();
admin_header('Inquiries', 'inquiries');
?>
<?php if (!$pdo): ?><?= db_error_box() ?><?php endif; ?>
<?php if ($flash): ?><div class="alert alert-success"><?= e($flash) ?></div><?php endif; ?>
<div class="filters">
    <a class="<?= $filter === '' ? 'active' : '' ?>" href="inquiries.php">All</a>
    <?php foreach ($statuses as $status): ?>
    <a class="<?= $filter === $status ? 'active' : '' ?>" href="inquiries.php?status=<?= $status ?>"><?= ucfirst($status) ?></a>
    <?php endforeach; ?>
</div>
<?php if (!$rows): ?>
    <div class="panel"><p class="empty">No inquiries<?= $filter ? ' with status "' . e($filter) . '"' : '' ?> yet.</p></div>
<?php endif; ?>
<?php foreach ($rows as $row): ?>
<article class="panel inquiry">
    <div class="panel-head">
        <div>
            <h2><?= e($row['name']) ?> <span class="status-pill status-<?= e($row['status']) ?>"><?= e($row['status']) ?></span></h2>
            <p class="muted mb-0">
                <a href="mailto:<?= e($row['email']) ?>"><?= e($row['email']) ?></a>
                <?= $row['phone'] ? ' · ' . e($row['phone']) : '' ?>
                <?= $row['company'] ? ' · ' . e($row['company']) : '' ?>
                · <?= e($row['product'] ?: 'General inquiry') ?>
                · <?= e(date('d M Y, H:i', strtotime((string) $row['created_at']))) ?>
            </p>
        </div>
        <form method="post" class="actions">
            <?= csrf_field() ?><input type="hidden" name="id" value="<?= (int) $row['id'] ?>">
            <?php foreach ($statuses as $status): if ($status !== $row['status']): ?>
            <button class="btn btn-outline btn-sm" name="action" value="<?= $status ?>">Mark <?= $status ?></button>
            <?php endif; endforeach; ?>
            <button class="btn btn-danger btn-sm" name="action" value="delete" onclick="return confirm('Delete this inquiry?');">Delete</button>
        </form>
    </div>
    <p class="inquiry-message"><?= nl2br(e($row['message'])) ?></p>
</article>
<?php endforeach; ?>
<?php admin_footer(); ?>
