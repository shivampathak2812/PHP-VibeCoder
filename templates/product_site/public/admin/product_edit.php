<?php

declare(strict_types=1);

require_once __DIR__ . '/../../includes/admin.php';

require_admin();

$pdo = db();
$id = (int) ($_GET['id'] ?? $_POST['id'] ?? 0);
$errors = [];
$categories = categories();
$form = [
    'name' => '', 'slug' => '', 'category_id' => '', 'tagline' => '', 'description' => '',
    'features' => '', 'specs' => '', 'deliverables' => '', 'applications' => '',
    'price' => '', 'sort_order' => '0', 'is_featured' => 0, 'is_active' => 1,
];

if ($pdo && $id && $_SERVER['REQUEST_METHOD'] !== 'POST') {
    $stmt = $pdo->prepare('SELECT * FROM products WHERE id = :id');
    $stmt->execute([':id' => $id]);
    $row = $stmt->fetch();

    if (!$row) {
        admin_flash('Product not found.');
        header('Location: products.php');
        exit;
    }

    $form = array_merge($form, $row);
    $form['features'] = implode("\n", json_list($row['features']));
    $form['deliverables'] = implode("\n", json_list($row['deliverables']));
    $form['applications'] = implode("\n", json_list($row['applications']));
    $form['specs'] = implode("\n", array_map(fn ($pair) => ($pair[0] ?? '') . ': ' . ($pair[1] ?? ''), json_list($row['specs'])));
}

if ($pdo && $_SERVER['REQUEST_METHOD'] === 'POST') {
    foreach (array_keys($form) as $key) {
        $form[$key] = is_int($form[$key]) ? (isset($_POST[$key]) ? 1 : 0) : trim((string) ($_POST[$key] ?? ''));
    }
    $form['slug'] = slugify($form['slug'] !== '' ? $form['slug'] : $form['name']);

    if (!csrf_valid()) {
        $errors[] = 'Your session expired. Please try again.';
    }
    if (mb_strlen($form['name']) < 2) {
        $errors[] = 'Please enter the product name.';
    }
    if ($form['category_id'] === '') {
        $errors[] = 'Please choose a category.';
    }

    $check = $pdo->prepare('SELECT id FROM products WHERE slug = :slug AND id <> :id');
    $check->execute([':slug' => $form['slug'], ':id' => $id]);
    if ($check->fetch()) {
        $errors[] = 'Another product already uses this URL slug.';
    }

    if (!$errors) {
        $values = [
            ':name'         => $form['name'],
            ':slug'         => $form['slug'],
            ':category_id'  => (int) $form['category_id'],
            ':tagline'      => $form['tagline'],
            ':description'  => $form['description'],
            ':features'     => json_encode(parse_lines($form['features']), JSON_UNESCAPED_UNICODE),
            ':specs'        => json_encode(parse_pairs($form['specs']), JSON_UNESCAPED_UNICODE),
            ':deliverables' => json_encode(parse_lines($form['deliverables']), JSON_UNESCAPED_UNICODE),
            ':applications' => json_encode(parse_lines($form['applications']), JSON_UNESCAPED_UNICODE),
            ':price'        => $form['price'],
            ':sort_order'   => (int) $form['sort_order'],
            ':is_featured'  => $form['is_featured'],
            ':is_active'    => $form['is_active'],
        ];

        if ($id) {
            $values[':id'] = $id;
            $pdo->prepare(
                'UPDATE products SET name = :name, slug = :slug, category_id = :category_id, tagline = :tagline,
                 description = :description, features = :features, specs = :specs, deliverables = :deliverables,
                 applications = :applications, price = :price, sort_order = :sort_order,
                 is_featured = :is_featured, is_active = :is_active WHERE id = :id'
            )->execute($values);
            admin_flash('Product saved.');
        } else {
            $pdo->prepare(
                'INSERT INTO products (name, slug, category_id, tagline, description, features, specs, deliverables,
                 applications, price, sort_order, is_featured, is_active)
                 VALUES (:name, :slug, :category_id, :tagline, :description, :features, :specs, :deliverables,
                 :applications, :price, :sort_order, :is_featured, :is_active)'
            )->execute($values);
            admin_flash('Product added.');
        }

        header('Location: products.php');
        exit;
    }
}

admin_header($id ? 'Edit product' : 'Add product', 'products');
?>
<?php if (!$pdo): ?><?= db_error_box() ?><?php endif; ?>
<?php if ($errors): ?><div class="alert alert-error"><?php foreach ($errors as $error): ?><div><?= e($error) ?></div><?php endforeach; ?></div><?php endif; ?>
<form method="post" class="panel form">
    <?= csrf_field() ?>
    <input type="hidden" name="id" value="<?= $id ?>">
    <div class="form-grid">
        <div class="field"><label for="name">Name *</label><input id="name" name="name" value="<?= e($form['name']) ?>" required></div>
        <div class="field"><label for="slug">URL slug</label><input id="slug" name="slug" value="<?= e($form['slug']) ?>"><span class="hint">Leave empty to create it from the name.</span></div>
        <div class="field"><label for="category_id">Category *</label>
            <select id="category_id" name="category_id" required>
                <option value="">Choose…</option>
                <?php foreach ($categories as $category): ?>
                <option value="<?= (int) $category['id'] ?>"<?= (string) $form['category_id'] === (string) $category['id'] ? ' selected' : '' ?>><?= e($category['name']) ?></option>
                <?php endforeach; ?>
            </select></div>
        <div class="field"><label for="price">Price</label><input id="price" name="price" value="<?= e($form['price']) ?>" placeholder="e.g. On request"></div>
    </div>
    <div class="field"><label for="tagline">Tagline</label><input id="tagline" name="tagline" value="<?= e($form['tagline']) ?>"></div>
    <div class="field"><label for="description">Description</label><textarea id="description" name="description" rows="5"><?= e($form['description']) ?></textarea></div>
    <div class="form-grid">
        <div class="field"><label for="features">Key features</label><textarea id="features" name="features" rows="6"><?= e($form['features']) ?></textarea><span class="hint">One per line.</span></div>
        <div class="field"><label for="specs">Specifications</label><textarea id="specs" name="specs" rows="6"><?= e($form['specs']) ?></textarea><span class="hint">One per line as Name: Value.</span></div>
        <div class="field"><label for="deliverables">Deliverables</label><textarea id="deliverables" name="deliverables" rows="4"><?= e($form['deliverables']) ?></textarea><span class="hint">One per line.</span></div>
        <div class="field"><label for="applications">Applications</label><textarea id="applications" name="applications" rows="4"><?= e($form['applications']) ?></textarea><span class="hint">One per line.</span></div>
    </div>
    <div class="form-grid">
        <div class="field"><label for="sort_order">Sort order</label><input id="sort_order" name="sort_order" type="number" value="<?= e($form['sort_order']) ?>"></div>
        <div class="field checks">
            <label><input type="checkbox" name="is_featured" value="1"<?= $form['is_featured'] ? ' checked' : '' ?>> Featured on home page</label>
            <label><input type="checkbox" name="is_active" value="1"<?= $form['is_active'] ? ' checked' : '' ?>> Visible on website</label>
        </div>
    </div>
    <div class="btn-group">
        <button class="btn btn-primary" type="submit">Save product</button>
        <a class="btn btn-outline" href="products.php">Cancel</a>
    </div>
</form>
<?php admin_footer(); ?>
