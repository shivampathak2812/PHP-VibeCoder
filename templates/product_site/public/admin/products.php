<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

require_admin();

$pdo = db();

if ($pdo && $_SERVER['REQUEST_METHOD'] === 'POST' && csrf_valid()) {
    $id = (int) ($_POST['id'] ?? 0);

    if (($_POST['action'] ?? '') === 'delete') {
        $pdo->prepare('DELETE FROM products WHERE id = :id')->execute([':id' => $id]);
        admin_flash('Product deleted.');
    } elseif (($_POST['action'] ?? '') === 'toggle') {
        $pdo->prepare('UPDATE products SET is_active = 1 - is_active WHERE id = :id')->execute([':id' => $id]);
        admin_flash('Product visibility changed.');
    }

    header('Location: products.php');
    exit;
}

$rows = $pdo ? $pdo->query(
    'SELECT p.*, c.name AS category_name FROM products p
     LEFT JOIN categories c ON c.id = p.category_id
     ORDER BY p.sort_order, p.name'
)->fetchAll() : [];
$flash = admin_flash();

admin_header('Products', 'products');
?>
<?php if (!$pdo): ?><?= db_error_box() ?><?php endif; ?>
<?php if ($flash): ?><div class="alert alert-success"><?= e($flash) ?></div><?php endif; ?>
<div class="panel">
    <div class="panel-head"><h2><?= count($rows) ?> products</h2><a class="btn btn-primary btn-sm" href="product_edit.php">Add product</a></div>
    <?php if (!$rows): ?>
        <p class="empty">No products yet. <a href="product_edit.php">Add your first product</a>.</p>
    <?php else: ?>
    <div class="table-wrap">
        <table class="table">
            <thead><tr><th>Product</th><th>Category</th><th>Price</th><th>Status</th><th class="text-right">Actions</th></tr></thead>
            <tbody>
            <?php foreach ($rows as $row): ?>
                <tr>
                    <td><strong><?= e($row['name']) ?></strong><?= $row['is_featured'] ? ' <span class="badge">Featured</span>' : '' ?><br><small class="muted"><?= e($row['tagline']) ?></small></td>
                    <td><?= e($row['category_name'] ?? '-') ?></td>
                    <td><?= e($row['price'] ?: 'On request') ?></td>
                    <td><span class="status-pill status-<?= $row['is_active'] ? 'live' : 'hidden' ?>"><?= $row['is_active'] ? 'Live' : 'Hidden' ?></span></td>
                    <td class="actions">
                        <a class="btn btn-outline btn-sm" href="product_edit.php?id=<?= (int) $row['id'] ?>">Edit</a>
                        <a class="btn btn-outline btn-sm" href="../product.php?slug=<?= e($row['slug']) ?>" target="_blank" rel="noopener">View</a>
                        <form method="post" class="inline">
                            <?= csrf_field() ?><input type="hidden" name="id" value="<?= (int) $row['id'] ?>">
                            <button class="btn btn-outline btn-sm" name="action" value="toggle"><?= $row['is_active'] ? 'Hide' : 'Publish' ?></button>
                        </form>
                        <form method="post" class="inline" onsubmit="return confirm('Delete this product?');">
                            <?= csrf_field() ?><input type="hidden" name="id" value="<?= (int) $row['id'] ?>">
                            <button class="btn btn-danger btn-sm" name="action" value="delete">Delete</button>
                        </form>
                    </td>
                </tr>
            <?php endforeach; ?>
            </tbody>
        </table>
    </div>
    <?php endif; ?>
</div>
<?php admin_footer(); ?>
