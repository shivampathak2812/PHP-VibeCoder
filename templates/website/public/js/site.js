// site.js - provided file: mobile menu, active link, reveal on scroll.
(function () {
    document.documentElement.classList.add('js');

    var header = document.querySelector('.site-header');
    var toggle = document.querySelector('.nav-toggle');

    if (header && toggle) {
        toggle.addEventListener('click', function () {
            var open = header.classList.toggle('nav-open');
            toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        });
        header.querySelectorAll('.nav a').forEach(function (link) {
            link.addEventListener('click', function () {
                header.classList.remove('nav-open');
                toggle.setAttribute('aria-expanded', 'false');
            });
        });
    }

    var page = location.pathname.split('/').pop() || 'index.php';
    document.querySelectorAll('.nav-links a').forEach(function (link) {
        var target = (link.getAttribute('href') || '').split('?')[0].split('#')[0];
        if (target === page) {
            link.classList.add('active');
            link.setAttribute('aria-current', 'page');
        }
    });

    var items = document.querySelectorAll('.reveal');
    if (!('IntersectionObserver' in window)) {
        items.forEach(function (el) { el.classList.add('is-visible'); });
        return;
    }
    var observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
            if (entry.isIntersecting) {
                entry.target.classList.add('is-visible');
                observer.unobserve(entry.target);
            }
        });
    }, { threshold: 0.12 });
    items.forEach(function (el) { observer.observe(el); });
})();
