"""
Rules and provided files for WEBSITE requests (company site, product
site, landing page, homepage, portfolio, ...). Apps such as a CRM or a
to-do list do not get them: they keep the plain app rules.

The provided files (templates/website) give every site the same tested
design system, so the model writes page content and layout instead of
a new stylesheet each time.
"""

import re
import shutil
from pathlib import Path


WEBSITE_TEMPLATE_DIR = (
    Path(__file__).resolve().parent.parent / "templates" / "website"
)

WEBSITE_PATTERN = re.compile(
    r"\b(web\s?site|web\s?page|landing(\s|-)?page|home\s?page|homepage|"
    r"company\s+(site|page|profile)|business\s+(site|page)|portfolio|"
    r"product\s+(site|page|catalog|catalogue|showcase)|catalog|catalogue|"
    r"brochure|e-?commerce|online\s+store|"
    r"shop\s+(site|page)|marketing\s+(site|page)|clone)\b",
    re.IGNORECASE,
)


def is_website(requirement):
    """True when the request asks for a public-facing website."""

    return bool(WEBSITE_PATTERN.search(requirement or ""))


WEBSITE_DESIGN_RULES = """
WEBSITE QUALITY (this request is a public website: it must look and
work like a real, launched product company site, not a demo):

Provided design system (added automatically, do NOT write these files):
- public/css/base.css  tokens, reset, layout and components. Classes:
  layout .container .section .section-alt .section-dark .section-head
  .eyebrow .lead .grid .grid-2 .grid-3 .grid-4 .split
  buttons .btn .btn-primary .btn-outline .btn-light .btn-lg .btn-sm
  .btn-block .btn-group
  header .site-header .brand .brand-mark .nav .nav-links .nav-toggle
  (button with one <span>, aria-label="Menu")
  hero .hero .hero-center .hero-visual .hero-points .text-gradient
  (wrap words of the h1 in <span> for the gradient)
  cards .card .card-icon .card-link .badge
  products .product-card .product-media .product-body .price
  .feature-list .filters .search
  others .steps .step .stat .cta-band .faq (details/summary)
  .page-hero .breadcrumb
  forms .form-card .form .form-grid .field .hint .alert .alert-success
  .alert-error .contact-list
  admin .table-wrap .table .empty
  footer .site-footer .footer-grid .footer-bottom
  utilities .text-center .muted .mt-0 .mt-2 .mt-4 .mb-0 .mb-4 .reveal
- public/js/site.js    mobile menu toggle, active nav link, .reveal
  animation on scroll.
Every page links, in this order: css/base.css, then css/style.css; and
loads js/site.js with defer before </body>.
style.css is SHORT (brand only): override --brand, --brand-dark,
--brand-soft and --accent in :root with colors that fit the business,
plus at most a few page-specific rules. Never restyle base classes.
Add the Inter font: <link rel="preconnect" href="https://fonts.googleapis.com">
and https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap

Pages and structure:
- All pages in public/ (index.php, products.php or services.php,
  product.php?slug=..., about.php, contact.php, plus admin pages only
  if asked). Shared includes/header.php and includes/footer.php.
- Paths are RELATIVE: href="css/style.css", href="contact.php",
  action="contact.php". Never start a link, src or action with "/":
  the site runs in a sub-folder (http://localhost/<project>/public/).
- Header: .brand with a .brand-mark (initials), .nav-links, a primary
  CTA button ("Get a quote", "Contact sales", ...), .nav-toggle.
- Home page, in this order: hero (eyebrow, strong h1, lead, two
  buttons, .hero-points, and a .hero-visual built from HTML/inline SVG
  such as a product mock-up or spec panel); products or services grid;
  "why us" / key benefits; how it works (.steps); industries or use
  cases; FAQ (4-6 real questions); .cta-band; footer.
- Footer: brand + one-line description, 3 link columns (Products,
  Company, Contact), copyright with date('Y').
- Each page: its own <title>, <meta name="description">, Open Graph
  title/description, <meta name="viewport">, and an inline SVG favicon.
  One <h1> per page. Semantic <header> <main id="main"> <section>
  <footer>, a .skip-link, alt text on images, labels on inputs.

Content:
- Write specific, professional copy for THIS business (what it sells,
  for whom, outcomes). No lorem ipsum, no "Welcome to our website".
- Never invent facts presented as real: no fake client names, logos,
  testimonials, awards, certifications, phone numbers, addresses or
  statistics. Use what the user gave; otherwise write sections that
  do not need them, and put contact details in clearly marked
  constants at the top of includes/header.php for the owner to fill.
- Icons: small inline SVGs (stroke="currentColor"); no icon fonts, no
  hot-linked or stock images. Use .product-media gradients with an SVG
  icon instead of photos.

Products (when the business sells products or services):
- Store them in a products table (name, slug UNIQUE, category,
  short_description, description, features as text with one per line,
  price or "on request", is_active, sort_order) with realistic sample
  rows via INSERT IGNORE. List page with category .filters and a
  search box (GET, bound parameters); detail page by slug with
  features, a "Request a quote" button that opens contact.php?product=
  <slug> with the product preselected; 404-style message for an
  unknown slug.

Contact / inquiry form:
- Saves to an inquiries table (name, email, company, phone, product,
  message, created_at), validates on the server, keeps the typed
  values after an error, shows .alert-success after saving, uses a
  CSRF token created once per session, and a hidden honeypot field
  ("website") that must stay empty.
"""


def copy_website_files(project_dir):
    """
    Copies base.css and site.js into the project's public/ folder (or
    the project root when there is no public/). Files the model wrote
    itself are kept.
    """

    project_dir = Path(project_dir)
    source_root = WEBSITE_TEMPLATE_DIR / "public"

    if not source_root.is_dir():
        return

    target_root = project_dir / "public"
    if not target_root.is_dir():
        target_root = project_dir

    for source in source_root.rglob("*"):
        if not source.is_file():
            continue
        target = target_root / source.relative_to(source_root)
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
