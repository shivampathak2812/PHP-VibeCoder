"""
Product websites from a tested kit (templates/product_site).

For a product / company website the model does not write PHP, HTML or
CSS. It writes the CONTENT as JSON (brand, hero, product lines,
products with specs, benefits, FAQ, ...). This module checks and
cleans that JSON, copies the kit, writes config/site.json and adds the
products to schema.sql. Every site gets the same premium, tested
design, admin panel and inquiry form; only the content differs.
"""

import json
import re
import shutil
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
KIT_DIR = BASE_DIR / "templates" / "product_site"
PHP_BASE_DIR = BASE_DIR / "templates" / "php_base"

ICON_NAMES = [
    "chip", "cpu", "network", "usb", "shield", "bolt", "layers", "gear",
    "chart", "globe", "cloud", "code", "box", "check", "users", "star",
    "truck", "heart", "leaf", "cart", "factory", "car", "phone", "mail",
    "pin", "clock", "doc", "arrow", "search", "medical", "satellite",
    "battery", "lock", "rocket", "wrench", "home", "tag", "download",
]

PRODUCT_SITE_PATTERN = re.compile(
    r"\b(web\s?site|home\s?page|homepage|landing\s?page|company\s+(site|page|profile)|"
    r"business\s+(site|page)|product\s+(site|page|catalog|catalogue|showcase)|"
    r"catalog|catalogue|corporate\s+site|clone)\b",
    re.IGNORECASE,
)

# Requests that need their own app logic, not a product website.
# ("demo booking" / "book a demo" is a website goal, not a booking app.)
APP_PATTERN = re.compile(
    r"\b(cart|checkout|payment|(?<!demo\s)booking(?!\s+(?:a\s+)?demo)|reservation|appointment|crm|erp|"
    r"inventory|dashboard|todo|to-do|quiz|blog|forum|chat|lms|course|"
    r"student|hospital|school|library|hotel|restaurant\s+order|"
    r"register(ation)?\s+system|login\s+system|api)\b",
    re.IGNORECASE,
)


def is_product_site(requirement):
    """A website for a company and its products or services."""

    text = requirement or ""
    return bool(PRODUCT_SITE_PATTERN.search(text)) and not APP_PATTERN.search(text)


PRODUCT_SITE_PROMPT = """
You are a senior B2B copywriter and product marketer. Write the CONTENT
for a premium product-company website. The site's code, design and admin
panel already exist; you only fill them in. Return ONLY one JSON object
(no markdown fences, no explanations) with exactly this shape:

{
  "brand": {
    "name": "Company name",
    "short": "2-3 letter monogram, e.g. SI",
    "tagline": "max 8 words",
    "description": "one sentence: what the company sells and for whom",
    "primary_color": "#RRGGBB that fits the industry",
    "accent_color": "#RRGGBB, brighter, contrasts with primary"
  },
  "announcement": "optional short news line, or \\"\\"",
  "hero": {
    "eyebrow": "max 6 words",
    "title": "strong headline, max 7 words",
    "highlight": "2-4 words shown in gradient after the title",
    "subtitle": "1-2 sentences, concrete outcome for the buyer",
    "primary_cta": "e.g. Request a quote",
    "secondary_cta": "e.g. Explore products",
    "points": ["3 short proof points, max 4 words each"]
  },
  "visual": {
    "title": "window title, e.g. Product overview",
    "product": "flagship product name",
    "subtitle": "short line under it",
    "icon": "icon name",
    "rows": [["Spec label", "value"], 4 rows of real specs],
    "badge_one": "max 3 words", "badge_two": "max 3 words"
  },
  "trust_label": "e.g. Built on industry standards",
  "trust": ["4-6 standards, technologies or certifications the products really use (NOT client names)"],
  "sections": {
    "categories_title": "...", "categories_text": "one sentence",
    "products_title": "...",
    "benefits_title": "...", "benefits_text": "one or two sentences",
    "steps_title": "...",
    "industries_title": "...", "industries_text": "one sentence"
  },
  "categories": [
    {"name": "Product line", "slug": "kebab-case", "description": "max 14 words", "icon": "icon name"}
  ],
  "products": [
    {
      "name": "...", "slug": "kebab-case", "category": "slug of its category",
      "tagline": "one sentence",
      "description": "2 short paragraphs separated by a blank line",
      "features": ["5-7 specific features"],
      "specs": [["Specification", "Value"], 5-8 rows],
      "deliverables": ["3-5 items the buyer receives"],
      "applications": ["3-5 use cases"],
      "price": "\\"On request\\" unless the user gave prices",
      "featured": true or false
    }
  ],
  "benefits": [{"title": "...", "text": "one sentence", "icon": "icon name"}],
  "steps": [{"title": "...", "text": "one sentence"}],
  "industries": [{"name": "...", "text": "one or two sentences", "icon": "icon name", "points": ["3 short points"]}],
  "about": {
    "title": "...",
    "paragraphs": ["3 paragraphs about mission, expertise and approach"],
    "values": [{"title": "...", "text": "one sentence", "icon": "icon name"}]
  },
  "faq": [{"q": "...", "a": "1-2 sentences"}],
  "cta": {"title": "...", "text": "one sentence", "button": "e.g. Talk to sales"},
  "contact": {"email": "", "phone": "", "address": "", "response_time": "e.g. Within one business day"}
}

Rules:
- Counts: 3-4 categories, 6-9 products (every category has at least 2,
  3-4 marked featured), 4 benefits, 4 steps, 4 industries, 3-4 about
  values, 5-6 FAQ.
- Icon names only from: {icons}.
- Specific, expert, professional copy for THIS business and its buyers.
  Use real technical terms of the industry. No lorem ipsum, no filler
  like "Welcome to our website" or "We are the best".
- Never invent facts presented as real: no client names, testimonials,
  awards, years in business, employee counts or statistics, and no
  email, phone or address unless the user gave them (leave "").
- Use the user's own wording, products and details wherever given.
"""


def build_prompt(requirement, attachment_note=""):
    return (
        PRODUCT_SITE_PROMPT.replace("{icons}", ", ".join(ICON_NAMES))
        + attachment_note
        + f"\nUSER REQUIREMENT:\n{requirement}\n"
    )


# ----------------------------------------------------------------
# Content checks
# ----------------------------------------------------------------

def parse_content(text):
    """JSON object from the model answer (tolerates ``` fences)."""

    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")

    if start < 0 or end <= start:
        raise ValueError("The answer contains no JSON object.")

    return json.loads(text[start:end + 1])


def _slug(text):
    slug = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return slug or "item"


def _str(value, limit=600):
    return str(value if value is not None else "").strip()[:limit]


def _list(value, limit=12):
    if not isinstance(value, list):
        return []
    return [_str(item, 300) for item in value if _str(item)][:limit]


def _pairs(value, limit=12):
    pairs = []
    for item in value if isinstance(value, list) else []:
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            pairs.append([_str(item[0], 80), _str(item[1], 160)])
        elif isinstance(item, dict) and item:
            key, val = next(iter(item.items()))
            pairs.append([_str(key, 80), _str(val, 160)])
    return [p for p in pairs if p[0]][:limit]


def _icon(name, default="box"):
    return name if name in ICON_NAMES else default


def _color(value, default):
    return value if isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value) else default


def normalize(content):
    """
    Checks and cleans the model's JSON. Raises ValueError when it is
    unusable (no brand name or no products), so the caller can retry.
    """

    if not isinstance(content, dict):
        raise ValueError("Content must be a JSON object.")

    brand = content.get("brand") or {}
    name = _str(brand.get("name"), 80)

    if not name:
        raise ValueError("brand.name is missing.")

    short = _str(brand.get("short"), 3) or "".join(w[0] for w in name.split()[:2]).upper()

    categories, seen = [], set()
    for item in content.get("categories") or []:
        if not isinstance(item, dict) or not _str(item.get("name")):
            continue
        slug = _slug(item.get("slug") or item.get("name"))
        if slug in seen:
            continue
        seen.add(slug)
        categories.append({
            "name": _str(item["name"], 80),
            "slug": slug,
            "description": _str(item.get("description"), 200),
            "icon": _icon(item.get("icon")),
        })

    if not categories:
        categories = [{"name": "Products", "slug": "products", "description": "", "icon": "box"}]

    products, used = [], set()
    for i, item in enumerate(content.get("products") or []):
        if not isinstance(item, dict) or not _str(item.get("name")):
            continue
        slug = _slug(item.get("slug") or item.get("name"))
        while slug in used:
            slug += "-2"
        used.add(slug)
        category = _slug(item.get("category") or "")
        if category not in seen:
            category = categories[0]["slug"]
        products.append({
            "name": _str(item["name"], 150),
            "slug": slug,
            "category": category,
            "tagline": _str(item.get("tagline"), 250),
            "description": _str(item.get("description"), 3000),
            "features": _list(item.get("features")),
            "specs": _pairs(item.get("specs")),
            "deliverables": _list(item.get("deliverables")),
            "applications": _list(item.get("applications")),
            "price": _str(item.get("price"), 70) or "On request",
            "featured": bool(item.get("featured")),
            "sort_order": i,
        })

    if not products:
        raise ValueError("No products in the content.")

    if not any(p["featured"] for p in products):
        for product in products[:3]:
            product["featured"] = True

    def items(key, fields, icon_default=None, limit=8):
        out = []
        for item in content.get(key) or []:
            if not isinstance(item, dict):
                continue
            row = {f: _str(item.get(f), 400) for f in fields}
            if icon_default:
                row["icon"] = _icon(item.get("icon"), icon_default)
            if "points" in item:
                row["points"] = _list(item.get("points"), 5)
            if any(row.get(f) for f in fields):
                out.append(row)
        return out[:limit]

    hero = content.get("hero") or {}
    visual = content.get("visual") or {}
    about = content.get("about") or {}
    sections = content.get("sections") or {}
    cta = content.get("cta") or {}
    contact = content.get("contact") or {}
    flagship = next((p for p in products if p["featured"]), products[0])

    site = {
        "brand": {
            "name": name,
            "short": short,
            "tagline": _str(brand.get("tagline"), 120),
            "description": _str(brand.get("description"), 300),
            "primary_color": _color(brand.get("primary_color"), "#2563eb"),
            "accent_color": _color(brand.get("accent_color"), "#06b6d4"),
        },
        "announcement": _str(content.get("announcement"), 140),
        "hero": {
            "eyebrow": _str(hero.get("eyebrow"), 80),
            "title": _str(hero.get("title"), 120) or name,
            "highlight": _str(hero.get("highlight"), 60),
            "subtitle": _str(hero.get("subtitle"), 400),
            "primary_cta": _str(hero.get("primary_cta"), 40) or "Request a quote",
            "secondary_cta": _str(hero.get("secondary_cta"), 40) or "Explore products",
            "points": _list(hero.get("points"), 3),
        },
        "visual": {
            "title": _str(visual.get("title"), 60) or "Product overview",
            "product": _str(visual.get("product"), 80) or flagship["name"],
            "subtitle": _str(visual.get("subtitle"), 100) or flagship["tagline"][:100],
            "icon": _icon(visual.get("icon"), "chip"),
            "rows": _pairs(visual.get("rows"), 4) or flagship["specs"][:4],
            "badge_one": _str(visual.get("badge_one"), 30),
            "badge_two": _str(visual.get("badge_two"), 30),
        },
        "trust_label": _str(content.get("trust_label"), 60),
        "trust": _list(content.get("trust"), 6),
        "sections": {k: _str(v, 300) for k, v in sections.items() if isinstance(v, str)},
        "benefits": items("benefits", ["title", "text"], "check", 4),
        "steps": items("steps", ["title", "text"], limit=4),
        "industries": items("industries", ["name", "text"], "globe", 6),
        "about": {
            "title": _str(about.get("title"), 120) or f"About {name}",
            "paragraphs": _list(about.get("paragraphs"), 5),
            "values": [
                {"title": _str(v.get("title"), 80), "text": _str(v.get("text"), 300),
                 "icon": _icon(v.get("icon"), "star")}
                for v in (about.get("values") or []) if isinstance(v, dict) and v.get("title")
            ][:4],
        },
        "faq": [
            {"q": _str(f.get("q"), 200), "a": _str(f.get("a"), 600)}
            for f in (content.get("faq") or []) if isinstance(f, dict) and f.get("q")
        ][:8],
        "cta": {
            "title": _str(cta.get("title"), 100) or "Ready to get started?",
            "text": _str(cta.get("text"), 250),
            "button": _str(cta.get("button"), 40) or "Contact sales",
        },
        "contact": {
            "email": _str(contact.get("email"), 120),
            "phone": _str(contact.get("phone"), 40),
            "address": _str(contact.get("address"), 200),
            "response_time": _str(contact.get("response_time"), 60) or "Within one business day",
        },
    }

    return site, categories, products


# ----------------------------------------------------------------
# Writing the project
# ----------------------------------------------------------------

def _sql(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    text = str(value).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def seed_sql(categories, products):
    lines = ["", "-- Product data (safe to run again: INSERT IGNORE on unique slugs)"]

    for i, c in enumerate(categories):
        lines.append(
            "INSERT IGNORE INTO categories (name, slug, description, icon, sort_order) VALUES ("
            + ", ".join(_sql(v) for v in (c["name"], c["slug"], c["description"], c["icon"], i))
            + ");"
        )

    for p in products:
        values = (
            p["name"], p["slug"], p["tagline"], p["description"],
            json.dumps(p["features"], ensure_ascii=False),
            json.dumps(p["specs"], ensure_ascii=False),
            json.dumps(p["deliverables"], ensure_ascii=False),
            json.dumps(p["applications"], ensure_ascii=False),
            p["price"], p["featured"], p["sort_order"],
        )
        lines.append(
            "INSERT IGNORE INTO products (category_id, name, slug, tagline, description, features, specs, "
            "deliverables, applications, price, is_featured, sort_order) SELECT id, "
            + ", ".join(_sql(v) for v in values)
            + f" FROM categories WHERE slug = {_sql(p['category'])};"
        )

    return "\n".join(lines) + "\n"


def database_name(project_name):
    name = re.sub(r"[^a-z0-9_]+", "_", (project_name or "site").lower()).strip("_") or "site"
    name = name[:48]
    return name if name.endswith(("_site", "_website", "_web")) else name + "_site"


SETUP_TEXT = """PROJECT OVERVIEW
{name} product website: home page, product catalog with filters and search, product detail pages with specifications, solutions, about, an inquiry form, and an admin panel for products and inquiries.

SETUP
1. Copy the project folder into htdocs (for example D:\\xampp\\htdocs\\{folder}).
2. Start Apache and MySQL in the XAMPP Control Panel.
3. Open http://localhost/{folder}/ - the database "{db}" and the sample products are created automatically.
4. Create the admin account once at http://localhost/{folder}/public/admin/setup.php, then sign in at public/admin/login.php.
5. Edit texts and colors in config/site.json; manage products and inquiries in the admin panel.
"""


def build_project(project_dir, content, project_name):
    """
    Writes the complete site into project_dir. Returns a short text
    (overview + setup) for the UI.
    """

    site, categories, products = normalize(content)
    project_dir = Path(project_dir)
    project_dir.mkdir(parents=True, exist_ok=True)

    shutil.copytree(KIT_DIR, project_dir, dirs_exist_ok=True)

    for rel in ("src/Database.php", "config/database.php"):
        target = project_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PHP_BASE_DIR / rel, target)

    db = database_name(project_name or project_dir.name)

    config = project_dir / "config" / "database.php"
    config.write_text(
        config.read_text(encoding="utf-8").replace("getenv('DB_NAME') ?: 'app'", f"getenv('DB_NAME') ?: '{db}'"),
        encoding="utf-8",
    )

    env = (PHP_BASE_DIR / ".env.example")
    if env.is_file():
        (project_dir / ".env.example").write_text(
            env.read_text(encoding="utf-8").replace("DB_NAME=app", f"DB_NAME={db}"), encoding="utf-8"
        )

    (project_dir / "config" / "site.json").write_text(
        json.dumps(site, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    schema = project_dir / "schema.sql"
    schema.write_text(
        f"CREATE DATABASE IF NOT EXISTS `{db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;\n"
        f"USE `{db}`;\n\n"
        + (KIT_DIR / "schema.sql").read_text(encoding="utf-8")
        + seed_sql(categories, products),
        encoding="utf-8",
    )

    (project_dir / "index.php").write_text(
        "<?php\n// Opens the website when you visit http://localhost/<project-folder>/\n"
        "header('Location: public/index.php');\nexit;\n",
        encoding="utf-8",
    )

    text = SETUP_TEXT.format(name=site["brand"]["name"], folder=project_dir.name, db=db)
    (project_dir / "README.txt").write_text(text, encoding="utf-8")

    return text
