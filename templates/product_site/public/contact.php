<?php

declare(strict_types=1);

require_once __DIR__ . '/../includes/layout.php';

$products = products();
$contact = (array) s('contact', []);
$errors = [];
$sent = false;
$form = [
    'name'    => '',
    'email'   => '',
    'company' => '',
    'phone'   => '',
    'product' => trim((string) ($_GET['product'] ?? '')),
    'message' => ($_GET['type'] ?? '') === 'datasheet' ? 'Please send me the datasheet.' : '',
];

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    foreach (array_keys($form) as $key) {
        $form[$key] = trim((string) ($_POST[$key] ?? ''));
    }

    if (!csrf_valid()) {
        $errors[] = 'Your session expired. Please submit the form again.';
    }
    if (($_POST['website'] ?? '') !== '') {
        $errors[] = 'Your message could not be sent.';
    }
    if (mb_strlen($form['name']) < 2) {
        $errors[] = 'Please enter your name.';
    }
    if (!filter_var($form['email'], FILTER_VALIDATE_EMAIL)) {
        $errors[] = 'Please enter a valid email address.';
    }
    if ($form['phone'] !== '' && !preg_match('/^[0-9+()\-\s]{7,20}$/', $form['phone'])) {
        $errors[] = 'Please enter a valid phone number.';
    }
    if (mb_strlen($form['message']) < 10) {
        $errors[] = 'Please tell us a little more (at least 10 characters).';
    }

    if (!$errors) {
        $pdo = db();
        if (!$pdo) {
            $errors[] = 'Could not connect to the database. Start MySQL in the XAMPP Control Panel and try again.';
        } else {
            try {
                $stmt = $pdo->prepare(
                    'INSERT INTO inquiries (name, email, company, phone, product, message)
                     VALUES (:name, :email, :company, :phone, :product, :message)'
                );
                $productName = '';
                foreach ($products as $product) {
                    if ($product['slug'] === $form['product']) {
                        $productName = $product['name'];
                    }
                }
                $stmt->execute([
                    ':name'    => mb_substr($form['name'], 0, 120),
                    ':email'   => mb_substr($form['email'], 0, 160),
                    ':company' => mb_substr($form['company'], 0, 160),
                    ':phone'   => mb_substr($form['phone'], 0, 30),
                    ':product' => mb_substr($productName, 0, 160),
                    ':message' => $form['message'],
                ]);
                $sent = true;
                $form = array_fill_keys(array_keys($form), '');
            } catch (PDOException $e) {
                error_log($e->getMessage());
                $errors[] = Database::debug() ? $e->getMessage() : 'Your message could not be saved. Please try again.';
            }
        }
    }
}

render_header('Contact', 'Talk to our team about products, pricing and support.', 'contact');
?>
<section class="page-hero">
    <div class="container">
        <nav class="breadcrumb" aria-label="Breadcrumb"><a href="index.php">Home</a> / Contact</nav>
        <h1>Let's talk about your project</h1>
        <p>Tell us what you need. Our team replies with pricing, availability and next steps.</p>
    </div>
</section>

<section class="section">
    <div class="container contact-grid">
        <div class="form-card">
            <?php if ($sent): ?>
                <div class="alert alert-success"><?= icon('check', 'icon-sm') ?> Thank you! Your inquiry was received. We will get back to you soon.</div>
            <?php endif; ?>
            <?php if ($errors): ?>
                <div class="alert alert-error"><?php foreach ($errors as $error): ?><div><?= e($error) ?></div><?php endforeach; ?></div>
            <?php endif; ?>
            <form method="post" action="contact.php" class="form" novalidate>
                <?= csrf_field() ?>
                <div class="hp" aria-hidden="true"><label>Website <input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
                <div class="form-grid">
                    <div class="field"><label for="name">Full name *</label><input id="name" name="name" required value="<?= e($form['name']) ?>" autocomplete="name"></div>
                    <div class="field"><label for="email">Work email *</label><input id="email" name="email" type="email" required value="<?= e($form['email']) ?>" autocomplete="email"></div>
                    <div class="field"><label for="company">Company</label><input id="company" name="company" value="<?= e($form['company']) ?>" autocomplete="organization"></div>
                    <div class="field"><label for="phone">Phone</label><input id="phone" name="phone" value="<?= e($form['phone']) ?>" autocomplete="tel"></div>
                </div>
                <div class="field">
                    <label for="product">Product of interest</label>
                    <select id="product" name="product">
                        <option value="">General inquiry</option>
                        <?php foreach ($products as $product): ?>
                        <option value="<?= e($product['slug']) ?>"<?= $form['product'] === $product['slug'] ? ' selected' : '' ?>><?= e($product['name']) ?></option>
                        <?php endforeach; ?>
                    </select>
                </div>
                <div class="field"><label for="message">How can we help? *</label><textarea id="message" name="message" required><?= e($form['message']) ?></textarea></div>
                <button class="btn btn-primary btn-lg" type="submit">Send inquiry <?= icon('arrow', 'icon-sm') ?></button>
                <p class="hint">We use your details only to answer this inquiry.</p>
            </form>
        </div>
        <aside class="contact-side">
            <h2>Other ways to reach us</h2>
            <ul class="contact-list">
                <?php if (!empty($contact['email'])): ?>
                <li><span class="card-icon"><?= icon('mail') ?></span><div><strong>Email</strong><a href="mailto:<?= e($contact['email']) ?>"><?= e($contact['email']) ?></a></div></li>
                <?php endif; ?>
                <?php if (!empty($contact['phone'])): ?>
                <li><span class="card-icon"><?= icon('phone') ?></span><div><strong>Phone</strong><span><?= e($contact['phone']) ?></span></div></li>
                <?php endif; ?>
                <?php if (!empty($contact['address'])): ?>
                <li><span class="card-icon"><?= icon('pin') ?></span><div><strong>Office</strong><span><?= e($contact['address']) ?></span></div></li>
                <?php endif; ?>
                <li><span class="card-icon"><?= icon('clock') ?></span><div><strong>Response time</strong><span><?= e(s('contact.response_time', 'Within one business day')) ?></span></div></li>
            </ul>
            <?php if ((array) s('faq', [])): ?>
            <div class="faq faq-compact">
                <?php foreach (array_slice((array) s('faq', []), 0, 3) as $item): ?>
                <details><summary><?= e($item['q'] ?? '') ?></summary><p><?= e($item['a'] ?? '') ?></p></details>
                <?php endforeach; ?>
            </div>
            <?php endif; ?>
        </aside>
    </div>
</section>
<?php render_footer(); ?>
