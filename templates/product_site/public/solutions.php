<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

render_header('Solutions', (string) s('sections.industries_text'), 'solutions');
?>
<section class="page-hero">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb"><a href="index.php">Home</a> / Solutions</nav>
        <h1><?= e(s('sections.industries_title', 'Solutions by industry')) ?></h1>
        <p><?= e(s('sections.industries_text')) ?></p>
    </div>
</section>

<section class="section">
    <div class="container solution-list">
        <?php foreach ((array) s('industries', []) as $i => $industry): ?>
        <article class="solution reveal<?= $i % 2 ? ' solution-flip' : '' ?>">
            <div class="solution-art"><span class="product-glow"></span><?= icon($industry['icon'] ?? 'globe', 'icon-hero') ?></div>
            <div>
                <span class="eyebrow">Industry</span>
                <h2><?= e($industry['name'] ?? '') ?></h2>
                <p class="lead"><?= e($industry['text'] ?? '') ?></p>
                <?php if (!empty($industry['points'])): ?>
                <ul class="check-list">
                    <?php foreach ((array) $industry['points'] as $point): ?>
                    <li><?= icon('check', 'icon-sm') ?><?= e($point) ?></li>
                    <?php endforeach; ?>
                </ul>
                <?php endif; ?>
                <a class="link-arrow" href="contact.php">Discuss your project <?= icon('arrow', 'icon-sm') ?></a>
            </div>
        </article>
        <?php endforeach; ?>
    </div>
</section>

<section class="section section-tight">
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
