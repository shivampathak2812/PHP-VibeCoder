<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

$category = trim((string) ($_GET['category'] ?? ''));
$query = trim((string) ($_GET['q'] ?? ''));
$categories = categories();
$items = products(['category' => $category, 'q' => $query]);
$dbOk = db() !== null;

$current = null;
foreach ($categories as $row) {
    if ($row['slug'] === $category) {
        $current = $row;
    }
}

render_header($current['name'] ?? 'Products', (string) ($current['description'] ?? s('sections.categories_text')), 'products');
?>
<section class="page-hero">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb"><a href="index.php">Home</a> / <a href="products.php">Products</a><?= $current ? ' / ' . e($current['name']) : '' ?></nav>
        <h1><?= e($current['name'] ?? s('sections.products_title', 'Products')) ?></h1>
        <p><?= e($current['description'] ?? s('sections.categories_text')) ?></p>
    </div>
</section>

<section class="section section-tight">
    <div class="container">
        <div class="toolbar">
            <div class="filters" role="list">
                <a role="listitem" class="<?= $category === '' ? 'active' : '' ?>" href="products.php<?= $query !== '' ? '?q=' . urlencode($query) : '' ?>">All</a>
                <?php foreach ($categories as $row): ?>
                <a role="listitem" class="<?= $category === $row['slug'] ? 'active' : '' ?>" href="products.php?category=<?= e($row['slug']) ?><?= $query !== '' ? '&amp;q=' . urlencode($query) : '' ?>"><?= e($row['name']) ?></a>
                <?php endforeach; ?>
            </div>
            <form class="search" method="get" action="products.php" role="search">
                <?php if ($category !== ''): ?><input type="hidden" name="category" value="<?= e($category) ?>"><?php endif; ?>
                <?= icon('search', 'icon-sm search-icon') ?>
                <input type="search" name="q" value="<?= e($query) ?>" placeholder="Search products" aria-label="Search products">
            </form>
        </div>

        <?php if (!$dbOk): ?>
            <?= db_error_box() ?>
        <?php elseif (!$items): ?>
            <div class="empty">
                <?= icon('search', 'icon-lg') ?>
                <h3>No products found</h3>
                <p>Try another category or search term, or <a href="contact.php">ask our team</a>.</p>
            </div>
        <?php else: ?>
            <p class="result-count"><?= count($items) ?> product<?= count($items) === 1 ? '' : 's' ?></p>
            <div class="grid grid-3">
                <?php foreach ($items as $product): ?>
                    <?= product_card($product) ?>
                <?php endforeach; ?>
            </div>
        <?php endif; ?>
    </div>
</section>

<section class="section section-tight">
    <div class="container">
        <div class="cta-band cta-compact">
            <div>
                <h2>Need something custom?</h2>
                <p><?= e(s('cta.text')) ?></p>
            </div>
            <a class="btn btn-light btn-lg" href="contact.php"><?= e(s('cta.button', 'Contact sales')) ?></a>
        </div>
    </div>
</section>
<?php render_footer(); ?>
