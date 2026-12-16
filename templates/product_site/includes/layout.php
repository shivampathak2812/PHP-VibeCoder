<?php

declare(strict_types=1);

require_once __DIR__ . '/bootstrap.php';

/**
 * Page header. $root is the path from the page to public/
 * ('' for public/*.php, '../' for public/admin/*.php).
 */
function render_header(string $title, string $description = '', string $active = '', string $root = ''): void
{
    $brand = s('brand.name', 'Company');
    $short = s('brand.short', mb_substr($brand, 0, 2));
    $primary = color((string) s('brand.primary_color'), '#2563eb');
    $accent = color((string) s('brand.accent_color'), '#06b6d4');
    $description = $description !== '' ? $description : s('brand.description');
    $pageTitle = $title === '' ? $brand . ' — ' . s('brand.tagline') : $title . ' | ' . $brand;
    $categories = categories();
    $favicon = rawurlencode(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="'
        . $primary . '"/><text x="50%" y="56%" text-anchor="middle" dominant-baseline="middle" font-family="Arial" '
        . 'font-weight="700" font-size="26" fill="#fff">' . htmlspecialchars($short, ENT_XML1) . '</text></svg>'
    );
    $nav = [
        'products'  => ['Products', 'products.php'],
        'solutions' => ['Solutions', 'solutions.php'],
        'about'     => ['About', 'about.php'],
        'contact'   => ['Contact', 'contact.php'],
    ];
    ?>
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?= e($pageTitle) ?></title>
    <meta name="description" content="<?= e($description) ?>">
    <meta property="og:title" content="<?= e($pageTitle) ?>">
    <meta property="og:description" content="<?= e($description) ?>">
    <meta property="og:type" content="website">
    <link rel="icon" href="data:image/svg+xml,<?= $favicon ?>">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap">
    <link rel="stylesheet" href="<?= $root ?>assets/css/site.css">
    <style>:root { --brand: <?= $primary ?>; --accent: <?= $accent ?>; }</style>
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<?php if (s('announcement') !== ''): ?>
<div class="announce"><div class="container"><?= e(s('announcement')) ?>
    <a href="<?= $root ?>contact.php"><?= e(s('cta.button', 'Contact us')) ?> <?= icon('arrow', 'icon-sm') ?></a></div></div>
<?php endif; ?>
<header class="site-header">
    <div class="container header-inner">
        <a class="brand" href="<?= $root ?>index.php">
            <span class="brand-mark"><?= e($short) ?></span>
            <span class="brand-text"><?= e($brand) ?></span>
        </a>
        <nav class="nav" aria-label="Main">
            <ul class="nav-links">
                <li class="has-menu">
                    <a href="<?= $root ?>products.php" class="<?= $active === 'products' ? 'active' : '' ?>">Products <span class="caret"></span></a>
                    <?php if ($categories): ?>
                    <div class="mega">
                        <div class="mega-grid">
                            <?php foreach ($categories as $category): ?>
                            <a class="mega-item" href="<?= $root ?>products.php?category=<?= e($category['slug']) ?>">
                                <span class="mega-icon"><?= icon($category['icon']) ?></span>
                                <span><strong><?= e($category['name']) ?></strong>
                                <small><?= e($category['description']) ?></small></span>
                            </a>
                            <?php endforeach; ?>
                        </div>
                        <a class="mega-all" href="<?= $root ?>products.php">View all products <?= icon('arrow', 'icon-sm') ?></a>
                    </div>
                    <?php endif; ?>
                </li>
                <?php foreach (array_slice($nav, 1, null, true) as $key => [$label, $href]): ?>
                <li><a href="<?= $root . $href ?>" class="<?= $active === $key ? 'active' : '' ?>"><?= e($label) ?></a></li>
                <?php endforeach; ?>
            </ul>
            <a class="btn btn-primary btn-sm" href="<?= $root ?>contact.php"><?= e(s('hero.primary_cta', 'Get a quote')) ?></a>
        </nav>
        <button class="nav-toggle" type="button" aria-label="Menu" aria-expanded="false"><span></span></button>
    </div>
</header>
<main id="main">
    <?php
}

function render_footer(string $root = ''): void
{
    $brand = s('brand.name', 'Company');
    $contact = (array) s('contact', []);
    $categories = categories();
    ?>
</main>
<footer class="site-footer">
    <div class="container">
        <div class="footer-grid">
            <div class="footer-about">
                <a class="brand brand-light" href="<?= $root ?>index.php">
                    <span class="brand-mark"><?= e(s('brand.short')) ?></span>
                    <span class="brand-text"><?= e($brand) ?></span>
                </a>
                <p><?= e(s('brand.description')) ?></p>
            </div>
            <div>
                <h4>Products</h4>
                <ul>
                    <?php foreach (array_slice($categories, 0, 6) as $category): ?>
                    <li><a href="<?= $root ?>products.php?category=<?= e($category['slug']) ?>"><?= e($category['name']) ?></a></li>
                    <?php endforeach; ?>
                    <li><a href="<?= $root ?>products.php">All products</a></li>
                </ul>
            </div>
            <div>
                <h4>Company</h4>
                <ul>
                    <li><a href="<?= $root ?>about.php">About us</a></li>
                    <li><a href="<?= $root ?>solutions.php">Solutions</a></li>
                    <li><a href="<?= $root ?>contact.php">Contact</a></li>
                    <li><a href="<?= $root ?>admin/login.php">Admin</a></li>
                </ul>
            </div>
            <div>
                <h4>Contact</h4>
                <ul class="footer-contact">
                    <?php if (!empty($contact['email'])): ?>
                    <li><?= icon('mail', 'icon-sm') ?><a href="mailto:<?= e($contact['email']) ?>"><?= e($contact['email']) ?></a></li>
                    <?php endif; ?>
                    <?php if (!empty($contact['phone'])): ?>
                    <li><?= icon('phone', 'icon-sm') ?><span><?= e($contact['phone']) ?></span></li>
                    <?php endif; ?>
                    <?php if (!empty($contact['address'])): ?>
                    <li><?= icon('pin', 'icon-sm') ?><span><?= e($contact['address']) ?></span></li>
                    <?php endif; ?>
                    <li><?= icon('arrow', 'icon-sm') ?><a href="<?= $root ?>contact.php">Send an inquiry</a></li>
                </ul>
            </div>
        </div>
        <div class="footer-bottom">
            <span>&copy; <?= date('Y') ?> <?= e($brand) ?>. All rights reserved.</span>
            <span><?= e(s('brand.tagline')) ?></span>
        </div>
    </div>
</footer>
<script src="<?= $root ?>assets/js/site.js" defer></script>
</body>
</html>
    <?php
}

/** Product card used on the home page and the products page. */
function product_card(array $product, string $root = ''): string
{
    $features = array_slice(json_list($product['features'] ?? ''), 0, 3);
    $html = '<article class="product-card reveal">'
        . '<a class="product-media" href="' . $root . 'product.php?slug=' . e($product['slug']) . '" aria-hidden="true" tabindex="-1">'
        . '<span class="product-glow"></span>' . icon($product['category_icon'] ?? 'box', 'icon-xl') . '</a>'
        . '<div class="product-body">'
        . '<span class="badge">' . e($product['category_name'] ?? '') . '</span>'
        . '<h3><a href="' . $root . 'product.php?slug=' . e($product['slug']) . '">' . e($product['name']) . '</a></h3>'
        . '<p>' . e($product['tagline']) . '</p>';

    if ($features) {
        $html .= '<ul class="mini-list">';
        foreach ($features as $feature) {
            $html .= '<li>' . icon('check', 'icon-sm') . e($feature) . '</li>';
        }
        $html .= '</ul>';
    }

    $html .= '<div class="product-foot"><span class="price">' . e($product['price'] ?: 'Price on request') . '</span>'
        . '<a class="link-arrow" href="' . $root . 'product.php?slug=' . e($product['slug']) . '">Details ' . icon('arrow', 'icon-sm') . '</a>'
        . '</div></div></article>';

    return $html;
}
