/* ==========================================================================
   Site interactions: theme, navigation, scroll reveal, charts, cite modal.
   Loaded with `defer`, so the DOM is parsed before this runs.
   ========================================================================== */
(function () {
    'use strict';

    var root = document.documentElement;

    // Mark the document as scripted so reveal animations can start from hidden.
    // Done here (not inline) so a failed script never hides the page content.
    root.classList.add('js');

    /* ---------------------------------------------------- Live announcer */
    var announceTimer = null;
    function announce(message) {
        var region = document.getElementById('srAnnouncer');
        if (!region || !message) { return; }
        if (announceTimer) { clearTimeout(announceTimer); }
        region.textContent = '';
        announceTimer = setTimeout(function () {
            region.textContent = message;
            announceTimer = null;
        }, 30);
    }

    /* ---------------------------------------------------------------- Theme */
    function currentTheme() {
        return root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    }

    function isDark() {
        return currentTheme() === 'dark';
    }

    function syncThemeChrome(theme) {
        var meta = document.querySelector('meta[name="theme-color"]');
        if (meta) {
            meta.setAttribute('content', theme === 'dark' ? '#0b1215' : '#f6f7f5');
        }
        document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
            btn.setAttribute('aria-label',
                theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
        });
    }

    function applyTheme(theme) {
        root.setAttribute('data-theme', theme);
        syncThemeChrome(theme);
        // Rebuild with the new colours but never replay the entrance animation.
        destroyCharts();
        renderCharts({ animate: false });
    }

    /* --------------------------------------------------------- Header state */
    // Raise the sticky header once the page scrolls, so it reads as a layer
    // above the content instead of blending into it.
    function initHeaderElevation() {
        var header = document.querySelector('header');
        if (!header) { return; }

        var ticking = false;

        function update() {
            var y = window.scrollY || window.pageYOffset || 0;
            header.classList.toggle('is-scrolled', y > 8);
            ticking = false;
        }

        function requestUpdate() {
            if (ticking) { return; }
            ticking = true;
            window.requestAnimationFrame(update);
        }

        update();
        window.addEventListener('scroll', requestUpdate, { passive: true });
    }

    /* ------------------------------------------------------- Navigation */
    var mobileNavQuery = window.matchMedia('(max-width: 1100px)');
    var hoverQuery = window.matchMedia('(hover: hover)');

    function setDropdownState(dd, open, hoverPreview) {
        dd.classList.toggle('is-open', open);
        if (open && hoverPreview) {
            dd.setAttribute('data-hover-preview', 'true');
        } else {
            dd.removeAttribute('data-hover-preview');
        }
        var btn = dd.querySelector(':scope > [data-dropdown-toggle]');
        if (btn) { btn.setAttribute('aria-expanded', open ? 'true' : 'false'); }
    }

    function closeDropdowns(keepInside) {
        document.querySelectorAll('.dropdown.is-open').forEach(function (dd) {
            if (keepInside && (dd === keepInside || dd.contains(keepInside))) { return; }
            setDropdownState(dd, false, false);
        });
    }

    function closeNav(restoreFocus) {
        var wasOpen = document.body.classList.contains('nav-open');
        document.body.classList.remove('nav-open');
        closeDropdowns();
        var toggle = document.querySelector('[data-nav-toggle]');
        if (toggle) {
            toggle.setAttribute('aria-expanded', 'false');
            if (restoreFocus && wasOpen) { toggle.focus(); }
        }
    }

    // Desktop hover preview: opens on pointerenter (non-touch) and closes on pointerleave
    // unless pinned open by a click on the trigger.
    document.querySelectorAll('.dropdown').forEach(function (dd) {
        dd.addEventListener('pointerenter', function (e) {
            if (mobileNavQuery.matches || !hoverQuery.matches || e.pointerType === 'touch') { return; }
            if (!dd.classList.contains('is-open')) {
                closeDropdowns(dd);
                setDropdownState(dd, true, true);
            }
        });

        dd.addEventListener('pointerleave', function (e) {
            if (e.pointerType === 'touch') { return; }
            if (dd.getAttribute('data-hover-preview') === 'true') {
                setDropdownState(dd, false, false);
            }
        });
    });

    if (mobileNavQuery.addEventListener) {
        mobileNavQuery.addEventListener('change', function (e) {
            if (!e.matches) {
                closeNav(false);
            }
        });
    }

    // Event delegation keeps listeners valid for the whole document lifetime.
    document.addEventListener('click', function (e) {
        var themeBtn = e.target.closest('[data-theme-toggle]');
        if (themeBtn) {
            var next = isDark() ? 'light' : 'dark';
            try {
                localStorage.setItem('theme', next);
            } catch (err) { /* storage disabled */ }
            applyTheme(next);
            return;
        }

        var dropdownBtn = e.target.closest('[data-dropdown-toggle]');
        if (dropdownBtn) {
            var dropdown = dropdownBtn.closest('.dropdown');
            if (!dropdown) { return; }
            if (dropdown.getAttribute('data-hover-preview') === 'true') {
                closeDropdowns(dropdown);
                setDropdownState(dropdown, true, false);
                return;
            }
            var willOpen = !dropdown.classList.contains('is-open');
            closeDropdowns(dropdown);
            setDropdownState(dropdown, willOpen, false);
            return;
        }

        if (!e.target.closest('.dropdown')) {
            closeDropdowns();
        }

        var navBtn = e.target.closest('[data-nav-toggle]');
        if (navBtn) {
            if (document.body.classList.contains('nav-open')) {
                closeNav(false);
            } else {
                document.body.classList.add('nav-open');
                navBtn.setAttribute('aria-expanded', 'true');
            }
            return;
        }

        if (e.target.closest('nav a') && mobileNavQuery.matches) {
            closeNav(false);
            return;
        }

        if (document.body.classList.contains('nav-open') && !e.target.closest('header')) {
            closeNav(false);
        }
    });

    // Close an open dropdown once keyboard focus leaves it.
    document.addEventListener('focusin', function (e) {
        var focusedDropdown = e.target.closest('.dropdown');
        closeDropdowns(focusedDropdown);
    });

    document.addEventListener('keydown', function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
            e.preventDefault();
            var searchInput = document.getElementById('site-search') ||
                document.querySelector('[data-pub-search]') ||
                document.querySelector('[data-pkg-search]');
            if (searchInput && document.getElementById('site-search')) {
                searchInput.focus();
                searchInput.select();
                return;
            }
            var searchLink = document.querySelector('.search-link');
            if (searchLink && searchLink.href) {
                window.location.href = searchLink.href;
                return;
            }
        }

        if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey) {
            var activeTag = (document.activeElement && document.activeElement.tagName) || '';
            if (!/^(INPUT|TEXTAREA|SELECT)$/.test(activeTag) && !document.activeElement.isContentEditable) {
                var pageFilter = document.getElementById('site-search') ||
                    document.querySelector('[data-pub-search]') ||
                    document.querySelector('[data-pkg-search]');
                if (pageFilter) {
                    e.preventDefault();
                    pageFilter.focus();
                    return;
                }
            }
        }

        if (e.key === 'Escape') {
            if (closeCiteModal()) { return; }
            var openDropdown = document.querySelector('.dropdown.is-open');
            if (openDropdown) {
                closeDropdowns();
                var trigger = openDropdown.querySelector(':scope > [data-dropdown-toggle]');
                if (trigger) { trigger.focus(); }
                return;
            }
            if (document.body.classList.contains('nav-open')) {
                closeNav(true);
            }
        }
    });

    /* ------------------------------------------------------------ Scroll UI */
    var observer = null;

    function observeReveals() {
        var els = document.querySelectorAll('.reveal:not(.is-visible)');
        if (!els.length) { return; }

        if (!('IntersectionObserver' in window)) {
            els.forEach(function (el) { el.classList.add('is-visible'); });
            return;
        }

        if (!observer) {
            observer = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('is-visible');
                        observer.unobserve(entry.target);
                    }
                });
            }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
        }

        els.forEach(function (el) { observer.observe(el); });
    }

    function stagger() {
        document.querySelectorAll('[data-stagger]').forEach(function (parent) {
            Array.prototype.forEach.call(parent.children, function (child, i) {
                if (child.classList.contains('reveal')) {
                    child.style.setProperty('--reveal-delay', Math.min(i, 10) * 55 + 'ms');
                }
            });
        });
    }

    /* -------------------------------------------------------- Pub filtering */
    // Progressive enhancement for /publications: the full list is rendered by
    // the server and stays visible if this script never runs.
    function initPubFilter() {
        var section = document.querySelector('[data-pub-filter]');
        if (!section) { return; }

        var list = section.querySelector('#pubList');
        var input = section.querySelector('[data-pub-search]');
        var select = section.querySelector('[data-pub-year]');
        var sortSelect = section.querySelector('[data-pub-sort]');
        var oaCheckbox = section.querySelector('[data-pub-oa]');
        var clear = section.querySelector('[data-pub-clear]');
        var counter = section.querySelector('[data-pub-count]');
        var empty = section.querySelector('[data-pub-empty]');
        if (!list || !input || !select) { return; }

        var items = Array.prototype.slice.call(list.querySelectorAll('.publication-item'));
        var dividers = Array.prototype.slice.call(list.querySelectorAll('[data-year-divider]'));
        var dividerByYear = {};
        dividers.forEach(function (divider) {
            dividerByYear[divider.getAttribute('data-year-divider')] = divider;
        });
        var total = items.length;

        try {
            var params = new URLSearchParams(window.location.search);
            if (params.get('q')) {
                input.value = params.get('q');
            }
            if (params.get('year')) {
                select.value = params.get('year');
            }
            if (sortSelect && params.get('sort')) {
                sortSelect.value = params.get('sort');
            }
            if (oaCheckbox && params.get('oa') === '1') {
                oaCheckbox.checked = true;
            }
        } catch (err) { /* ignore */ }

        function syncUrl(query, year, sort, oaOnly) {
            try {
                if (!window.history || !window.history.replaceState) { return; }
                var nextParams = new URLSearchParams(window.location.search);
                if (query) { nextParams.set('q', query); } else { nextParams.delete('q'); }
                if (year && year !== 'all') { nextParams.set('year', year); } else { nextParams.delete('year'); }
                if (sort && sort !== 'newest') { nextParams.set('sort', sort); } else { nextParams.delete('sort'); }
                if (oaOnly) { nextParams.set('oa', '1'); } else { nextParams.delete('oa'); }
                var qs = nextParams.toString();
                window.history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
            } catch (err) { /* ignore */ }
        }

        function sortedItems(mode) {
            return items.slice().sort(function (a, b) {
                var yearA = parseInt(a.dataset.year || '0', 10) || 0;
                var yearB = parseInt(b.dataset.year || '0', 10) || 0;
                if (mode === 'oldest') {
                    return yearA - yearB;
                }
                if (mode === 'citations') {
                    var citesA = parseInt(a.dataset.citations || '0', 10) || 0;
                    var citesB = parseInt(b.dataset.citations || '0', 10) || 0;
                    if (citesB !== citesA) { return citesB - citesA; }
                }
                if (mode === 'if') {
                    var ifA = parseFloat(a.dataset.impactFactor || '0') || 0;
                    var ifB = parseFloat(b.dataset.impactFactor || '0') || 0;
                    if (ifB !== ifA) { return ifB - ifA; }
                }
                return yearB - yearA;
            });
        }

        function apply(updateHistory) {
            var query = input.value.trim().toLowerCase();
            var year = select.value;
            var sort = sortSelect ? sortSelect.value : 'newest';
            var oaOnly = Boolean(oaCheckbox && oaCheckbox.checked);
            var chronological = (sort === 'newest' || sort === 'oldest');
            var sorted = sortedItems(sort);
            var visibleCounts = {};
            var shown = 0;

            items.forEach(function (item) {
                var matchesYear = (year === 'all' || item.dataset.year === year);
                var matchesQuery = !query || (item.dataset.search || '').indexOf(query) !== -1;
                var matchesOa = !oaOnly || item.dataset.openAccess === 'true';
                var visible = matchesYear && matchesQuery && matchesOa;
                item.hidden = !visible;
                if (visible) {
                    shown += 1;
                    visibleCounts[item.dataset.year] = (visibleCounts[item.dataset.year] || 0) + 1;
                }
            });

            dividers.forEach(function (divider) {
                var dividerYear = divider.getAttribute('data-year-divider');
                var count = visibleCounts[dividerYear] || 0;
                divider.hidden = !chronological || count === 0;
                var countEl = divider.querySelector('[data-year-count]');
                if (countEl) {
                    countEl.textContent = count + ' ' + (count === 1 ? 'paper' : 'papers');
                }
            });

            var fragment = document.createDocumentFragment();
            if (chronological) {
                var placedYears = {};
                sorted.forEach(function (item) {
                    if (item.hidden) { return; }
                    var itemYear = item.dataset.year;
                    if (!placedYears[itemYear]) {
                        var divider = dividerByYear[itemYear];
                        if (divider && !divider.hidden) { fragment.appendChild(divider); }
                        placedYears[itemYear] = true;
                    }
                    fragment.appendChild(item);
                });
                sorted.forEach(function (item) {
                    if (!item.hidden) { return; }
                    fragment.appendChild(item);
                });
            } else {
                sorted.forEach(function (item) { fragment.appendChild(item); });
            }
            list.appendChild(fragment);

            if (counter) {
                counter.textContent = shown + ' of ' + total + ' shown';
            }
            if (empty) {
                empty.hidden = shown !== 0;
            }
            if (updateHistory) {
                syncUrl(input.value.trim(), year, sort, oaOnly);
            }
        }

        input.addEventListener('input', function () { apply(true); });
        select.addEventListener('change', function () { apply(true); });
        if (sortSelect) {
            sortSelect.addEventListener('change', function () { apply(true); });
        }
        if (oaCheckbox) {
            oaCheckbox.addEventListener('change', function () { apply(true); });
        }
        if (clear) {
            clear.addEventListener('click', function () {
                input.value = '';
                select.value = 'all';
                if (sortSelect) { sortSelect.value = 'newest'; }
                if (oaCheckbox) { oaCheckbox.checked = false; }
                apply(true);
                input.focus();
            });
        }

        apply(false);
    }

    /* ------------------------------------------------------- Book filtering */
    // Progressive enhancement for /books: all books stay visible without JS;
    // the language pills only narrow down the server-rendered list.
    function initBookFilter() {
        var section = document.querySelector('[data-book-filter]');
        if (!section) { return; }

        var buttons = Array.prototype.slice.call(section.querySelectorAll('[data-book-lang]'));
        var items = Array.prototype.slice.call(section.querySelectorAll('[data-book-item]'));
        var counter = section.querySelector('[data-book-count]');
        var empty = section.querySelector('[data-book-empty]');
        if (!buttons.length || !items.length) { return; }
        var total = items.length;

        function apply(code, updateUrl) {
            var shown = 0;
            items.forEach(function (item) {
                var visible = (code === 'all' || item.getAttribute('data-lang') === code);
                item.hidden = !visible;
                if (visible) { shown += 1; }
            });
            buttons.forEach(function (btn) {
                var active = btn.getAttribute('data-book-lang') === code;
                btn.classList.toggle('is-active', active);
                btn.setAttribute('aria-pressed', active ? 'true' : 'false');
            });
            if (counter) { counter.textContent = shown + ' of ' + total + ' shown'; }
            if (empty) { empty.hidden = shown !== 0; }
            if (updateUrl) {
                try {
                    if (window.history && window.history.replaceState) {
                        var nextParams = new URLSearchParams(window.location.search);
                        if (code === 'all') { nextParams.delete('lang'); } else { nextParams.set('lang', code); }
                        var qs = nextParams.toString();
                        window.history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
                    }
                } catch (err) { /* ignore */ }
            }
        }

        var initial = 'all';
        try {
            var params = new URLSearchParams(window.location.search);
            var requested = params.get('lang');
            if (requested && buttons.some(function (btn) {
                return btn.getAttribute('data-book-lang') === requested;
            })) {
                initial = requested;
            }
        } catch (err) { /* ignore */ }

        buttons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                apply(btn.getAttribute('data-book-lang') || 'all', true);
            });
        });

        apply(initial, false);
    }

    /* -------------------------------------------------------- Pkg filtering */
    function initPkgFilter() {
        var section = document.querySelector('[data-pkg-filter]');
        if (!section) { return; }

        var list = section.querySelector('[data-pkg-list]');
        var input = section.querySelector('[data-pkg-search]');
        var clear = section.querySelector('[data-pkg-clear]');
        var counter = section.querySelector('[data-pkg-count]');
        var empty = section.querySelector('[data-pkg-empty]');
        if (!list || !input) { return; }

        var items = Array.prototype.slice.call(list.querySelectorAll('.pkg-item'));
        var groups = Array.prototype.slice.call(list.querySelectorAll('[data-year-group]'));
        var total = items.length;

        try {
            var params = new URLSearchParams(window.location.search);
            if (params.get('q')) {
                input.value = params.get('q');
            }
        } catch (err) { /* ignore */ }

        function syncUrl(query) {
            try {
                if (!window.history || !window.history.replaceState) { return; }
                var nextParams = new URLSearchParams(window.location.search);
                if (query) { nextParams.set('q', query); } else { nextParams.delete('q'); }
                var qs = nextParams.toString();
                window.history.replaceState(null, '', window.location.pathname + (qs ? '?' + qs : ''));
            } catch (err) { /* ignore */ }
        }

        function apply(updateHistory) {
            var rawQuery = input.value.trim();
            var query = rawQuery.toLowerCase();
            var shown = 0;

            items.forEach(function (item) {
                var visible = !query || (item.dataset.search || '').indexOf(query) !== -1;
                item.hidden = !visible;
                if (visible) { shown += 1; }
            });

            groups.forEach(function (group) {
                var visibleInGroup = group.querySelectorAll('.pkg-item:not([hidden])').length;
                group.hidden = (visibleInGroup === 0);
            });

            if (counter) {
                counter.textContent = shown + ' of ' + total + ' shown';
            }
            if (empty) {
                empty.hidden = shown !== 0;
            }
            if (updateHistory) {
                syncUrl(rawQuery);
            }
        }

        input.addEventListener('input', function () { apply(true); });
        if (clear) {
            clear.addEventListener('click', function () {
                input.value = '';
                apply(true);
                input.focus();
            });
        }
        apply(false);
    }

    /* ------------------------------------------------- Search type filtering */
    function initSearchTypeFilter() {
        var bar = document.querySelector('[data-search-type-filters]');
        var container = document.querySelector('[data-search-results]');
        if (!bar || !container) { return; }

        var buttons = Array.prototype.slice.call(bar.querySelectorAll('[data-filter-type]'));
        var items = Array.prototype.slice.call(container.querySelectorAll('[data-result-type]'));

        bar.addEventListener('click', function (e) {
            var btn = e.target.closest('[data-filter-type]');
            if (!btn) { return; }
            var selected = btn.getAttribute('data-filter-type') || 'all';

            buttons.forEach(function (b) {
                var active = (b === btn);
                b.classList.toggle('is-active', active);
                b.setAttribute('aria-pressed', active ? 'true' : 'false');
            });

            items.forEach(function (item) {
                var matches = (selected === 'all' || item.getAttribute('data-result-type') === selected);
                item.hidden = !matches;
            });
        });
    }

    /* ------------------------------------------------- Site log commit filter */
    function initCommitFilter() {
        var bar = document.querySelector('[data-commit-filters]');
        var list = document.querySelector('[data-commit-list]');
        if (!bar || !list) { return; }

        var buttons = Array.prototype.slice.call(bar.querySelectorAll('[data-commit-filter]'));
        var items = Array.prototype.slice.call(list.querySelectorAll('[data-commit-kind]'));

        bar.addEventListener('click', function (e) {
            var btn = e.target.closest('[data-commit-filter]');
            if (!btn) { return; }
            var selected = btn.getAttribute('data-commit-filter') || 'all';

            buttons.forEach(function (b) {
                var active = (b === btn);
                b.classList.toggle('is-active', active);
                b.setAttribute('aria-pressed', active ? 'true' : 'false');
            });

            items.forEach(function (item) {
                var matches = (selected === 'all' || item.getAttribute('data-commit-kind') === selected);
                item.hidden = !matches;
            });
        });
    }

    /* --------------------------------------------------------------- Charts */
    var charts = {};
    var palette = ['#0d5c46', '#2b6cb0', '#b45309', '#6d28d9', '#0e7490', '#be123c'];
    var darkPalette = ['#4fd1a5', '#60a5fa', '#fbbf24', '#a78bfa', '#22d3ee', '#fb7185'];
    var chartMotionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');

    function chartAnimation() {
        if (chartMotionQuery.matches) {
            return false;
        }
        return { duration: 300, easing: 'easeOutQuart' };
    }

    function destroyCharts() {
        Object.keys(charts).forEach(function (id) {
            try { charts[id].destroy(); } catch (err) { /* noop */ }
            delete charts[id];
        });
        document.querySelectorAll('canvas[data-chart-canvas]').forEach(function (c) {
            delete c.dataset.done;
        });
    }

    function themedConfig(cfg, animate) {
        var dark = isDark();
        var accent = dark ? '#4fd1a5' : '#0d5c46';
        var accent2 = dark ? '#76dfc0' : '#2b6cb0';
        var grid = dark ? 'rgba(234,240,242,0.08)' : 'rgba(17,24,28,0.08)';
        var tick = dark ? '#9ab0b8' : '#4a565e';

        cfg.options = cfg.options || {};
        cfg.options.animation = animate === false
            ? false
            : (cfg.options.animation || chartAnimation());
        cfg.options.responsive = true;
        cfg.options.maintainAspectRatio = false;
        cfg.options.plugins = cfg.options.plugins || {};
        cfg.options.plugins.legend = Object.assign({ display: cfg.data.datasets.length > 1 }, cfg.options.plugins.legend);
        cfg.options.plugins.tooltip = cfg.options.plugins.tooltip || {};
        cfg.options.plugins.tooltip.backgroundColor = dark ? '#18262c' : '#11181c';

        var scales = cfg.options.scales || {};
        ['x', 'y'].forEach(function (axis) {
            if (scales[axis] === false) { return; }
            var s = scales[axis] || {};
            s.grid = Object.assign({ color: grid, drawBorder: false }, s.grid);
            s.ticks = Object.assign({ color: tick, font: { family: "'Inter', sans-serif" } }, s.ticks);
            scales[axis] = s;
        });
        cfg.options.scales = scales;

        var urls = Array.isArray(cfg.urls) ? cfg.urls : null;
        if (urls) {
            delete cfg.urls;
            cfg.options.onClick = function (evt, elements) {
                if (!elements || !elements.length) { return; }
                var targetUrl = urls[elements[0].index];
                if (targetUrl) {
                    window.location.href = targetUrl;
                }
            };
            cfg.options.onHover = function (evt, elements) {
                var target = evt && evt.native && evt.native.target;
                if (!target) { return; }
                var hasUrl = Boolean(elements && elements.length && urls[elements[0].index]);
                target.style.cursor = hasUrl ? 'pointer' : 'default';
            };
        }

        var activePalette = dark ? darkPalette : palette;
        (cfg.data.datasets || []).forEach(function (ds, i) {
            var isLine = (cfg.type === 'line');
            var isPie = (cfg.type === 'doughnut' || cfg.type === 'pie');
            var base = i === 0 ? accent : (i === 1 ? accent2 : activePalette[i % activePalette.length]);

            if (isPie) {
                ds.backgroundColor = dark ? darkPalette : palette;
                ds.borderColor = dark ? '#111c21' : '#ffffff';
                ds.borderWidth = 2;
            } else if (isLine) {
                ds.borderColor = ds.borderColor || base;
                ds.backgroundColor = ds.backgroundColor || base;
                ds.borderWidth = ds.borderWidth || 2;
                ds.pointRadius = ds.pointRadius === undefined ? 2 : ds.pointRadius;
                ds.tension = ds.tension === undefined ? 0.35 : ds.tension;
                ds.fill = ds.fill === undefined ? false : ds.fill;
            } else {
                ds.backgroundColor = ds.backgroundColor || base;
                ds.borderColor = ds.borderColor || base;
                ds.borderRadius = ds.borderRadius || 6;
                ds.maxBarThickness = ds.maxBarThickness || 42;
            }
        });

        return cfg;
    }

    function renderCharts(options) {
        var animate = !options || options.animate !== false;
        if (typeof Chart === 'undefined') { return; }
        Chart.defaults.font.family = "'Inter', sans-serif";
        Chart.defaults.font.size = 12;

        document.querySelectorAll('script[type="application/json"][data-chart]').forEach(function (node) {
            var canvas = document.getElementById(node.getAttribute('data-chart'));
            if (!canvas || canvas.dataset.done || charts[canvas.id]) { return; }

            var cfg;
            try {
                cfg = JSON.parse(node.textContent);
            } catch (err) {
                return;
            }

            charts[canvas.id] = new Chart(canvas, themedConfig(cfg, animate));
            canvas.dataset.done = '1';
        });
    }

    /* ------------------------------------------------------------ Cite modal */
    var citeTrigger = null;

    function activateCiteTab(tabName, moveFocus) {
        var modal = document.getElementById('citeModal');
        if (!modal) { return; }
        var tabs = Array.prototype.slice.call(modal.querySelectorAll('[data-cite-tab]'));
        var panels = Array.prototype.slice.call(modal.querySelectorAll('[data-cite-panel]'));
        tabs.forEach(function (tab) {
            var active = tab.getAttribute('data-cite-tab') === tabName;
            tab.classList.toggle('is-active', active);
            tab.setAttribute('aria-selected', active ? 'true' : 'false');
            tab.setAttribute('tabindex', active ? '0' : '-1');
            if (active && moveFocus) {
                tab.focus();
            }
        });
        panels.forEach(function (panel) {
            var active = panel.getAttribute('data-cite-panel') === tabName;
            panel.classList.toggle('is-active', active);
        });
    }

    function copyToClipboard(element, btn) {
        if (!element || !btn) { return; }
        element.select();
        var original = btn.getAttribute('data-label') || btn.textContent.trim();
        if (!btn.getAttribute('data-label')) {
            btn.setAttribute('data-label', original);
        }
        var done = function () {
            if (btn._copyTimer) { clearTimeout(btn._copyTimer); }
            btn.textContent = 'Copied!';
            announce(original.replace(/^Copy\s+/i, '') + ' copied to clipboard');
            btn._copyTimer = setTimeout(function () {
                btn.textContent = btn.getAttribute('data-label') || original;
                btn._copyTimer = null;
            }, 2000);
        };
        if (navigator.clipboard) {
            navigator.clipboard.writeText(element.value).then(done, done);
        } else {
            try { document.execCommand('copy'); } catch (err) { /* noop */ }
            done();
        }
    }

    function setPageInert(inert) {
        ['header', 'main', 'footer'].forEach(function (selector) {
            var el = document.querySelector(selector);
            if (!el) { return; }
            if (inert) {
                el.setAttribute('inert', '');
            } else {
                el.removeAttribute('inert');
            }
        });
    }

    function openCiteModal(trigger) {
        var modal = document.getElementById('citeModal');
        if (!modal) { return; }
        citeTrigger = trigger;
        activateCiteTab('bibtex', false);
        modal.classList.add('is-open');
        document.body.classList.add('modal-open');
        setPageInert(true);
        var closeBtn = modal.querySelector('[data-cite-close]');
        if (closeBtn) { closeBtn.focus(); }
    }

    function closeCiteModal() {
        var modal = document.getElementById('citeModal');
        if (!modal || !modal.classList.contains('is-open')) { return false; }

        modal.classList.remove('is-open');
        document.body.classList.remove('modal-open');
        setPageInert(false);
        if (citeTrigger && typeof citeTrigger.focus === 'function') {
            citeTrigger.focus();
        }
        citeTrigger = null;
        return true;
    }

    // Keep keyboard focus inside the dialog while it is open, and support ARIA tab arrow navigation.
    document.addEventListener('keydown', function (e) {
        var modal = document.getElementById('citeModal');
        if (!modal || !modal.classList.contains('is-open')) { return; }

        var activeTab = document.activeElement && document.activeElement.closest('[data-cite-tab]');
        if (activeTab && (e.key === 'ArrowRight' || e.key === 'ArrowLeft' || e.key === 'Home' || e.key === 'End')) {
            e.preventDefault();
            var tabs = Array.prototype.slice.call(modal.querySelectorAll('[data-cite-tab]'));
            var idx = tabs.indexOf(activeTab);
            if (idx === -1) { return; }
            var nextIdx = idx;
            if (e.key === 'ArrowRight') { nextIdx = (idx + 1) % tabs.length; }
            else if (e.key === 'ArrowLeft') { nextIdx = (idx - 1 + tabs.length) % tabs.length; }
            else if (e.key === 'Home') { nextIdx = 0; }
            else if (e.key === 'End') { nextIdx = tabs.length - 1; }
            activateCiteTab(tabs[nextIdx].getAttribute('data-cite-tab'), true);
            return;
        }

        if (e.key !== 'Tab') { return; }

        var focusable = Array.prototype.filter.call(
            modal.querySelectorAll('button, textarea, input, select, a[href], [tabindex]:not([tabindex="-1"])'),
            function (el) { return el.offsetParent !== null; }
        );
        if (!focusable.length) { return; }

        var first = focusable[0];
        var last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
            e.preventDefault();
            last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
            e.preventDefault();
            first.focus();
        }
    });

    document.addEventListener('click', function (e) {
        var citeBtn = e.target.closest('.cite-btn');
        if (citeBtn) {
            var bibtexOutput = document.getElementById('bibtexOutput');
            var apaOutput = document.getElementById('apaOutput');
            if (!bibtexOutput || !apaOutput) { return; }

            bibtexOutput.value = citeBtn.getAttribute('data-bibtex') || '';
            apaOutput.value = citeBtn.getAttribute('data-apa') || '';

            var abntOutput = document.getElementById('abntOutput');
            var chicagoOutput = document.getElementById('chicagoOutput');
            if (abntOutput) { abntOutput.value = citeBtn.getAttribute('data-abnt') || ''; }
            if (chicagoOutput) { chicagoOutput.value = citeBtn.getAttribute('data-chicago') || ''; }

            var doi = citeBtn.getAttribute('data-doi') || '';
            var doiRow = document.getElementById('citeDoiRow');
            var doiText = document.getElementById('citeDoi');
            var copyDoiBtn = document.getElementById('copyDoiBtn');
            if (doiRow && doiText && copyDoiBtn) {
                doiRow.hidden = !doi;
                doiText.textContent = doi;
                if (doi) {
                    copyDoiBtn.setAttribute('data-copy-text', doi);
                } else {
                    copyDoiBtn.removeAttribute('data-copy-text');
                }
            }

            var shareUrl = citeBtn.getAttribute('data-share-url') || '';
            var shareTitle = citeBtn.getAttribute('data-title') || '';
            var shareBox = document.getElementById('citeShare');
            if (shareBox) {
                shareBox.hidden = !shareUrl;
                if (shareUrl) {
                    var encodedUrl = encodeURIComponent(shareUrl);
                    var encodedText = encodeURIComponent(shareTitle + ' ' + shareUrl);
                    var hrefs = {
                        linkedin: 'https://www.linkedin.com/sharing/share-offsite/?url=' + encodedUrl,
                        bluesky: 'https://bsky.app/intent/compose?text=' + encodedText,
                        mastodon: 'https://mastodon.social/share?text=' + encodedText,
                        email: 'mailto:?subject=' + encodeURIComponent(shareTitle) + '&body=' + encodedUrl
                    };
                    shareBox.querySelectorAll('[data-share]').forEach(function (link) {
                        var href = hrefs[link.getAttribute('data-share')];
                        if (href) { link.setAttribute('href', href); }
                    });
                }
            }

            openCiteModal(citeBtn);
            return;
        }

        var citeTab = e.target.closest('[data-cite-tab]');
        if (citeTab) {
            activateCiteTab(citeTab.getAttribute('data-cite-tab'), false);
            return;
        }

        if (e.target.closest('[data-cite-close]')) {
            closeCiteModal();
            return;
        }

        // Click on the modal backdrop closes it.
        if (e.target.classList && e.target.classList.contains('modal')) {
            closeCiteModal();
            return;
        }

        if (e.target.closest('#copyBtn')) {
            copyToClipboard(document.getElementById('bibtexOutput'), e.target.closest('#copyBtn'));
            return;
        }
        if (e.target.closest('#copyApaBtn')) {
            copyToClipboard(document.getElementById('apaOutput'), e.target.closest('#copyApaBtn'));
            return;
        }
        if (e.target.closest('#copyAbntBtn')) {
            copyToClipboard(document.getElementById('abntOutput'), e.target.closest('#copyAbntBtn'));
            return;
        }
        if (e.target.closest('#copyChicagoBtn')) {
            copyToClipboard(document.getElementById('chicagoOutput'), e.target.closest('#copyChicagoBtn'));
            return;
        }
    });

    /* ---------------------------------------------------- Print & Copy btns */
    document.addEventListener('click', function (e) {
        if (e.target.closest('[data-print]')) {
            window.print();
            return;
        }
        var copySnippetBtn = e.target.closest('[data-copy-text]');
        if (copySnippetBtn) {
            var text = copySnippetBtn.getAttribute('data-copy-text') || '';
            if (!text) { return; }
            var label = copySnippetBtn.getAttribute('aria-label') || copySnippetBtn.textContent.trim() || 'Text';
            var finish = function () {
                if (copySnippetBtn._copyTimer) { clearTimeout(copySnippetBtn._copyTimer); }
                copySnippetBtn.classList.add('is-copied');
                announce(label.replace(/^Copy\s+/i, '') + ' copied to clipboard');
                copySnippetBtn._copyTimer = setTimeout(function () {
                    copySnippetBtn.classList.remove('is-copied');
                    copySnippetBtn._copyTimer = null;
                }, 1800);
            };
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(text).then(finish, finish);
            } else {
                finish();
            }
        }
    });

    /* ----------------------------------------------------------- Bootstrap */
    function init() {
        syncThemeChrome(currentTheme());
        initHeaderElevation();
        stagger();
        observeReveals();
        initPubFilter();
        initBookFilter();
        initPkgFilter();
        initSearchTypeFilter();
        initCommitFilter();
        renderCharts();
    }

    if (document.readyState !== 'loading') {
        init();
    } else {
        document.addEventListener('DOMContentLoaded', init);
    }
})();
