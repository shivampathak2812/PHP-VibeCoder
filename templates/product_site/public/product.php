<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

$slug = trim((string) ($_GET['slug'] ?? ''));
$product = $slug !== '' ? product_by_slug($slug) : null;

if (!$product) {
    http_response_code(404);
    render_header('Product not found', '', 'products');
    ?>
    <section class="section">
        <div class="container empty">
            <?= icon('box', 'icon-lg') ?>
            <h1>Product not found</h1>
            <p>This product does not exist or is no longer available.</p>
            <a class="btn btn-primary" href="products.php">See all products</a>
        </div>
    </section>
    <?php
    render_footer();
    exit;
}

$features = json_list($product['features']);
$specs = json_list($product['specs']);
$deliverables = json_list($product['deliverables']);
$applications = json_list($product['applications']);
$related = array_values(array_filter(
    products(['category' => $product['category_slug'], 'limit' => 4]),
    fn (array $item): bool => $item['id'] !== $product['id']
));

render_header($product['name'], (string) $product['tagline'], 'products');
?>
<section class="product-hero">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb">
            <a href="index.php">Home</a> / <a href="products.php">Products</a> /
            <a href="products.php?category=<?= e($product['category_slug']) ?>"><?= e($product['category_name']) ?></a> /
            <?= e($product['name']) ?>
        </nav>
        <div class="product-hero-grid">
            <div>
                <span class="badge"><?= e($product['category_name']) ?></span>
                <h1><?= e($product['name']) ?></h1>
                <p class="lead"><?= e($product['tagline']) ?></p>
                <div class="btn-group">
                    <a class="btn btn-primary btn-lg" href="contact.php?product=<?= e($product['slug']) ?>">Request a quote <?= icon('arrow', 'icon-sm') ?></a>
                    <a class="btn btn-outline btn-lg" href="contact.php?product=<?= e($product['slug']) ?>&amp;type=datasheet"><?= icon('download', 'icon-sm') ?> Request datasheet</a>
                </div>
                <div class="meta-row">
                    <div><small>Price</small><strong><?= e($product['price'] ?: 'On request') ?></strong></div>
                    <?php foreach (array_slice($specs, 0, 2) as $spec): ?>
                    <div><small><?= e($spec[0] ?? '') ?></small><strong><?= e($spec[1] ?? '') ?></strong></div>
                    <?php endforeach; ?>
                </div>
            </div>
            <div class="product-visual">
                <div class="product-visual-inner">
                    <span class="product-glow"></span>
                    <?= icon($product['category_icon'] ?? 'box', 'icon-hero') ?>
                </div>
                <div class="diagram" aria-hidden="true">
                    <?php foreach (array_slice($features, 0, 4) as $feature): ?>
                    <span><?= e(mb_strimwidth($feature, 0, 28, '…')) ?></span>
                    <?php endforeach; ?>
                </div>
            </div>
        </div>
    </div>
</section>

<nav class="subnav" aria-label="Product sections">
    <div class="container">
        <a href="#overview">Overview</a>
        <?php if ($features): ?><a href="#features">Features</a><?php endif; ?>
        <?php if ($specs): ?><a href="#specs">Specifications</a><?php endif; ?>
        <?php if ($deliverables): ?><a href="#deliverables">Deliverables</a><?php endif; ?>
        <?php if ($applications): ?><a href="#applications">Applications</a><?php endif; ?>
    </div>
</nav>

<section class="section" id="overview">
    <div class="container detail-grid">
        <div class="detail-main">
            <h2>Overview</h2>
            <?php foreach (preg_split('/\R{2,}/', (string) $product['description']) as $paragraph): ?>
            <p><?= nl2br(e(trim($paragraph))) ?></p>
            <?php endforeach; ?>

            <?php if ($features): ?>
            <h2 id="features">Key features</h2>
            <ul class="check-grid">
                <?php foreach ($features as $feature): ?>
                <li><?= icon('check', 'icon-sm') ?><span><?= e($feature) ?></span></li>
                <?php endforeach; ?>
            </ul>
            <?php endif; ?>

            <?php if ($specs): ?>
            <h2 id="specs">Specifications</h2>
            <div class="table-wrap">
                <table class="table spec-table">
                    <tbody>
                    <?php foreach ($specs as $spec): ?>
                        <tr><th scope="row"><?= e($spec[0] ?? '') ?></th><td><?= e($spec[1] ?? '') ?></td></tr>
                    <?php endforeach; ?>
                    </tbody>
                </table>
            </div>
            <?php endif; ?>

            <?php if ($deliverables): ?>
            <h2 id="deliverables">What you get</h2>
            <div class="grid grid-2 deliverables">
                <?php foreach ($deliverables as $item): ?>
                <div class="deliverable"><?= icon('doc', 'icon-sm') ?><span><?= e($item) ?></span></div>
                <?php endforeach; ?>
            </div>
            <?php endif; ?>

            <?php if ($applications): ?>
            <h2 id="applications">Applications</h2>
            <div class="tags">
                <?php foreach ($applications as $item): ?><span><?= e($item) ?></span><?php endforeach; ?>
            </div>
            <?php endif; ?>
        </div>

        <aside class="detail-side">
            <div class="side-card">
                <h3>Talk to an expert</h3>
                <p>Get pricing, evaluation options and integration support for <?= e($product['name']) ?>.</p>
                <a class="btn btn-primary btn-block" href="contact.php?product=<?= e($product['slug']) ?>">Request a quote</a>
                <ul class="side-list">
                    <?php foreach ((array) s('hero.points', []) as $point): ?>
                    <li><?= icon('check', 'icon-sm') ?><?= e($point) ?></li>
                    <?php endforeach; ?>
                </ul>
            </div>
        </aside>
    </div>
</section>

<?php if ($related): ?>
<section class="section section-alt">
    <div class="container">
        <div class="section-head section-head-row">
            <div><span class="eyebrow">Related</span><h2>More in <?= e($product['category_name']) ?></h2></div>
            <a class="btn btn-outline" href="products.php?category=<?= e($product['category_slug']) ?>">View category</a>
        </div>
        <div class="grid grid-3">
            <?php foreach (array_slice($related, 0, 3) as $item): ?>
                <?= product_card($item) ?>
            <?php endforeach; ?>
        </div>
    </div>
</section>
<?php endif; ?>
<?php render_footer(); ?>
