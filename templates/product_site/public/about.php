<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

render_header('About', (string) s('brand.description'), 'about');
?>
<section class="page-hero">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb"><a href="index.php">Home</a> / About</nav>
        <h1><?= e(s('about.title', 'About us')) ?></h1>
        <p><?= e(s('brand.description')) ?></p>
    </div>
</section>

<section class="section">
    <div class="container split">
        <div class="prose">
            <span class="eyebrow">Our story</span>
            <?php foreach ((array) s('about.paragraphs', []) as $paragraph): ?>
            <p><?= e($paragraph) ?></p>
            <?php endforeach; ?>
        </div>
        <div class="about-panel">
            <span class="brand-mark brand-mark-xl"><?= e(s('brand.short')) ?></span>
            <h3><?= e(s('brand.name')) ?></h3>
            <p><?= e(s('brand.tagline')) ?></p>
            <ul class="check-list">
                <?php foreach ((array) s('hero.points', []) as $point): ?>
                <li><?= icon('check', 'icon-sm') ?><?= e($point) ?></li>
                <?php endforeach; ?>
            </ul>
        </div>
    </div>
</section>

<?php if ((array) s('about.values', [])): ?>
<section class="section section-alt">
    <div class="container">
        <div class="section-head">
            <span class="eyebrow">What we stand for</span>
            <h2>Our values</h2>
        </div>
        <div class="grid grid-<?= min(4, max(2, count((array) s('about.values', [])))) ?>">
            <?php foreach ((array) s('about.values', []) as $value): ?>
            <div class="feature card reveal">
                <span class="card-icon"><?= icon($value['icon'] ?? 'star') ?></span>
                <h3><?= e($value['title'] ?? '') ?></h3>
                <p><?= e($value['text'] ?? '') ?></p>
            </div>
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
            <a class="btn btn-light btn-lg" href="contact.php"><?= e(s('cta.button', 'Contact sales')) ?></a>
        </div>
    </div>
</section>
<?php render_footer(); ?>
