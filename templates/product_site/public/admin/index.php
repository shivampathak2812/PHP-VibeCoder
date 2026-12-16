<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

require_admin();

$pdo = db();
$stats = ['products' => 0, 'active' => 0, 'inquiries' => 0, 'new' => 0];
$recent = [];

if ($pdo) {
    $stats['products'] = (int) $pdo->query('SELECT COUNT(*) FROM products')->fetchColumn();
    $stats['active'] = (int) $pdo->query('SELECT COUNT(*) FROM products WHERE is_active = 1')->fetchColumn();
    $stats['inquiries'] = (int) $pdo->query('SELECT COUNT(*) FROM inquiries')->fetchColumn();
    $stats['new'] = (int) $pdo->query("SELECT COUNT(*) FROM inquiries WHERE status = 'new'")->fetchColumn();
    $recent = $pdo->query('SELECT * FROM inquiries ORDER BY created_at DESC, id DESC LIMIT 5')->fetchAll();
}

admin_header('Dashboard', 'dashboard');
?>
<?php if (!$pdo): ?><?= db_error_box() ?><?php endif; ?>
<div class="stats">
    <div class="stat-card"><span class="card-icon"><?= icon('box') ?></span><div><strong><?= $stats['products'] ?></strong><small>Products</small></div></div>
    <div class="stat-card"><span class="card-icon"><?= icon('check') ?></span><div><strong><?= $stats['active'] ?></strong><small>Live on website</small></div></div>
    <div class="stat-card"><span class="card-icon"><?= icon('mail') ?></span><div><strong><?= $stats['inquiries'] ?></strong><small>Inquiries</small></div></div>
    <div class="stat-card"><span class="card-icon"><?= icon('bolt') ?></span><div><strong><?= $stats['new'] ?></strong><small>New inquiries</small></div></div>
</div>

<div class="panel">
    <div class="panel-head"><h2>Latest inquiries</h2><a class="btn btn-outline btn-sm" href="inquiries.php">View all</a></div>
    <?php if (!$recent): ?>
        <p class="empty">No inquiries yet. They appear here when visitors use the contact form.</p>
    <?php else: ?>
    <div class="table-wrap">
        <table class="table">
            <thead><tr><th>Name</th><th>Email</th><th>Product</th><th>Status</th><th>Received</th></tr></thead>
            <tbody>
            <?php foreach ($recent as $row): ?>
                <tr>
                    <td><?= e($row['name']) ?><br><small class="muted"><?= e($row['company']) ?></small></td>
                    <td><a href="mailto:<?= e($row['email']) ?>"><?= e($row['email']) ?></a></td>
                    <td><?= e($row['product'] ?: 'General') ?></td>
                    <td><span class="status-pill status-<?= e($row['status']) ?>"><?= e($row['status']) ?></span></td>
                    <td><?= e(date('d M Y, H:i', strtotime((string) $row['created_at']))) ?></td>
                </tr>
            <?php endforeach; ?>
            </tbody>
        </table>
    </div>
    <?php endif; ?>
</div>

<div class="panel">
    <div class="panel-head"><h2>Quick actions</h2></div>
    <div class="btn-group">
        <a class="btn btn-primary" href="product_edit.php"><?= icon('box', 'icon-sm') ?> Add product</a>
        <a class="btn btn-outline" href="products.php">Manage products</a>
        <a class="btn btn-outline" href="../index.php" target="_blank" rel="noopener">Open website</a>
    </div>
</div>
<?php admin_footer(); ?>
