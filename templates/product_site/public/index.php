<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

// Featured first, then others, so the grid always fills whole rows of 3.
$featured = products(['featured' => true, 'limit' => 6]);
$rowCount = max(3, (int) (ceil(count($featured) / 3) * 3));
foreach (products() as $product) {
    if (count($featured) >= min($rowCount, 6)) {
        break;
    }
    if (!$product['is_featured']) {
        $featured[] = $product;
    }
}
$categories = categories();
$dbOk = db() !== null;

render_header('', '', 'home');
?>
<section class="hero">
    <div class="hero-bg" aria-hidden="true"></div>
    <div class="container hero-grid">
        <div class="hero-copy">
            <?php if (s('hero.eyebrow') !== ''): ?>
            <span class="pill"><span class="pill-dot"></span><?= e(s('hero.eyebrow')) ?></span>
            <?php endif; ?>
            <h1><?= e(s('hero.title')) ?> <span class="text-gradient"><?= e(s('hero.highlight')) ?></span></h1>
            <p class="lead"><?= e(s('hero.subtitle')) ?></p>
            <div class="btn-group">
                <a class="btn btn-primary btn-lg" href="products.php"><?= e(s('hero.secondary_cta', 'Explore products')) ?> <?= icon('arrow', 'icon-sm') ?></a>
                <a class="btn btn-ghost btn-lg" href="contact.php"><?= e(s('hero.primary_cta', 'Get a quote')) ?></a>
            </div>
            <ul class="hero-points">
                <?php foreach ((array) s('hero.points', []) as $point): ?>
                <li><?= icon('check', 'icon-sm') ?><?= e($point) ?></li>
                <?php endforeach; ?>
            </ul>
        </div>
        <div class="hero-visual reveal">
            <div class="window">
                <div class="window-bar"><span></span><span></span><span></span>
                    <em><?= e(s('visual.title', 'Product overview')) ?></em></div>
                <div class="window-body">
                    <div class="visual-head">
                        <span class="visual-icon"><?= icon(s('visual.icon', 'chip'), 'icon-lg') ?></span>
                        <div><strong><?= e(s('visual.product')) ?></strong><small><?= e(s('visual.subtitle')) ?></small></div>
                        <span class="status">Available</span>
                    </div>
                    <dl class="spec-rows">
                        <?php foreach ((array) s('visual.rows', []) as $row): ?>
                        <div><dt><?= e($row[0] ?? '') ?></dt><dd><?= e($row[1] ?? '') ?></dd></div>
                        <?php endforeach; ?>
                    </dl>
                    <div class="visual-bars" aria-hidden="true"><span style="--h:42%"></span><span style="--h:64%"></span><span style="--h:51%"></span><span style="--h:78%"></span><span style="--h:69%"></span><span style="--h:92%"></span><span style="--h:84%"></span></div>
                </div>
            </div>
            <div class="float-card float-a"><?= icon('shield', 'icon-sm') ?> <?= e(s('visual.badge_one', 'Quality assured')) ?></div>
            <div class="float-card float-b"><?= icon('bolt', 'icon-sm') ?> <?= e(s('visual.badge_two', 'Fast delivery')) ?></div>
        </div>
    </div>
    <?php if ((array) s('trust', [])): ?>
    <div class="container">
        <div class="trust">
            <span class="trust-label"><?= e(s('trust_label', 'Built on industry standards')) ?></span>
            <div class="trust-items">
                <?php foreach ((array) s('trust', []) as $item): ?>
                <span><?= e($item) ?></span>
                <?php endforeach; ?>
            </div>
        </div>
    </div>
    <?php endif; ?>
</section>

<?php if ($categories): ?>
<section class="section">
    <div class="container">
        <div class="section-head">
            <span class="eyebrow">Product lines</span>
            <h2><?= e(s('sections.categories_title', 'Everything you need, in one portfolio')) ?></h2>
            <p><?= e(s('sections.categories_text')) ?></p>
        </div>
        <div class="grid grid-<?= min(4, max(2, count($categories))) ?>">
            <?php foreach ($categories as $category): ?>
            <a class="category-card reveal" href="products.php?category=<?= e($category['slug']) ?>">
                <span class="card-icon"><?= icon($category['icon']) ?></span>
                <h3><?= e($category['name']) ?></h3>
                <p><?= e($category['description']) ?></p>
                <span class="link-arrow">Browse <?= icon('arrow', 'icon-sm') ?></span>
            </a>
            <?php endforeach; ?>
        </div>
    </div>
</section>
<?php endif; ?>

<section class="section section-alt">
    <div class="container">
        <div class="section-head section-head-row">
            <div>
                <span class="eyebrow">Featured products</span>
                <h2><?= e(s('sections.products_title', 'Featured products')) ?></h2>
            </div>
            <a class="btn btn-outline" href="products.php">All products <?= icon('arrow', 'icon-sm') ?></a>
        </div>
        <?php if (!$dbOk): ?>
            <?= db_error_box() ?>
        <?php elseif (!$featured): ?>
            <p class="empty">No products yet. Add them in the admin panel.</p>
        <?php else: ?>
        <div class="grid grid-3">
            <?php foreach ($featured as $product): ?>
                <?= product_card($product) ?>
            <?php endforeach; ?>
        </div>
        <?php endif; ?>
    </div>
</section>

<section class="section">
    <div class="container split">
        <div>
            <span class="eyebrow">Why <?= e(s('brand.name')) ?></span>
            <h2><?= e(s('sections.benefits_title', 'Built for teams that cannot afford to miss')) ?></h2>
            <p class="lead"><?= e(s('sections.benefits_text')) ?></p>
            <a class="btn btn-primary" href="about.php">About us <?= icon('arrow', 'icon-sm') ?></a>
        </div>
        <div class="grid grid-2 benefits">
            <?php foreach ((array) s('benefits', []) as $benefit): ?>
            <div class="feature reveal">
                <span class="card-icon"><?= icon($benefit['icon'] ?? 'check') ?></span>
                <h3><?= e($benefit['title'] ?? '') ?></h3>
                <p><?= e($benefit['text'] ?? '') ?></p>
            </div>
            <?php endforeach; ?>
        </div>
    </div>
</section>

<?php if ((array) s('steps', [])): ?>
<section class="section section-dark">
    <div class="container">
        <div class="section-head">
            <span class="eyebrow">How it works</span>
            <h2><?= e(s('sections.steps_title', 'From first call to delivery')) ?></h2>
        </div>
        <ol class="steps">
            <?php foreach ((array) s('steps', []) as $i => $step): ?>
            <li class="step reveal">
                <span class="step-num"><?= sprintf('%02d', $i + 1) ?></span>
                <h3><?= e($step['title'] ?? '') ?></h3>
                <p><?= e($step['text'] ?? '') ?></p>
            </li>
            <?php endforeach; ?>
        </ol>
    </div>
</section>
<?php endif; ?>

<?php if ((array) s('industries', [])): ?>
<section class="section">
    <div class="container">
        <div class="section-head">
            <span class="eyebrow">Solutions</span>
            <h2><?= e(s('sections.industries_title', 'Trusted across industries')) ?></h2>
        </div>
        <div class="grid grid-4">
            <?php foreach (array_slice((array) s('industries', []), 0, 4) as $industry): ?>
            <div class="industry reveal">
                <span class="card-icon"><?= icon($industry['icon'] ?? 'globe') ?></span>
                <h3><?= e($industry['name'] ?? '') ?></h3>
                <p><?= e($industry['text'] ?? '') ?></p>
            </div>
            <?php endforeach; ?>
        </div>
        <p class="text-center mt-4"><a class="link-arrow" href="solutions.php">See all solutions <?= icon('arrow', 'icon-sm') ?></a></p>
    </div>
</section>
<?php endif; ?>

<?php if ((array) s('faq', [])): ?>
<section class="section section-alt">
    <div class="container faq-wrap">
        <div>
            <span class="eyebrow">FAQ</span>
            <h2>Questions, answered</h2>
            <p class="lead">Can't find what you need? <a href="contact.php">Talk to our team</a>.</p>
        </div>
        <div class="faq">
            <?php foreach ((array) s('faq', []) as $i => $item): ?>
            <details<?= $i === 0 ? ' open' : '' ?>>
                <summary><?= e($item['q'] ?? '') ?></summary>
                <p><?= e($item['a'] ?? '') ?></p>
            </details>
            <?php endforeach; ?>
        </div>
    </div>
</section>
<?php endif; ?>

<section class="section">
    <div class="container">
        <div class="cta-band">
            <div>
                <h2><?= e(s('cta.title', 'Ready to get started?')) ?></h2>
                <p><?= e(s('cta.text')) ?></p>
            </div>
            <div class="btn-group">
                <a class="btn btn-light btn-lg" href="contact.php"><?= e(s('cta.button', 'Contact sales')) ?></a>
                <a class="btn btn-ghost-light btn-lg" href="products.php">Browse products</a>
            </div>
        </div>
    </div>
</section>
<?php render_footer(); ?>
