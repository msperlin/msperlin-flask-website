"""Full-site search ranking, snippet extraction, and XSS-safe highlighting."""

import re

from markupsafe import Markup, escape

_SEARCH_CACHE = {'items': None}

TYPE_ORDER = {
    'Publication': 0,
    'Research': 1,
    'Book': 2,
    'News': 3,
    'Slide': 4,
    'Award': 5,
    'Dataset': 6,
    'R package': 7,
    'Python package': 8,
}


def _index_text(*parts):
    """Flatten heterogeneous fields (str, int, None) into searchable text."""
    return ' '.join(str(part) for part in parts if part)


def _recency(item):
    """Numeric date used to sort results newest-first within a content type."""
    digits = re.sub(r'\D', '', item.get('date') or '')[:8]
    return int(digits) if digits else 0


def _highlight(text, terms):
    """Escape `text` and wrap matches of `terms` in <mark> (XSS-safe)."""
    safe = escape(str(text or ''))
    eligible = [t for t in terms if len(t) >= 2]
    if not eligible:
        return safe
    pattern = re.compile('|'.join(re.escape(t) for t in eligible), re.IGNORECASE)
    return Markup(pattern.sub(lambda m: '<mark>' + m.group(0) + '</mark>', safe))


def match_index(index_items, query, limit=200):
    """Simple AND search over index_items, with a short highlighted snippet."""
    terms = [t for t in re.split(r'\s+', (query or '').strip().lower()) if t]
    if not terms:
        return []

    results = []
    for item in index_items:
        haystack = item['text'].lower()
        if not all(term in haystack for term in terms):
            continue

        # Skip the title when choosing the snippet: repeating it right below the
        # heading adds no information.
        title_length = len(item['title'])
        position = haystack.find(terms[0])
        if 0 <= position < title_length:
            later = haystack.find(terms[0], title_length)
            if later >= 0:
                position = later

        snippet = ''
        if position >= 0:
            start = max(position - 60, 0)
            end = min(start + 240, len(item['text']))
            snippet = (
                ('…' if start else '')
                + item['text'][start:end].strip()
                + ('…' if end < len(item['text']) else '')
            )

        results.append(dict(
            item,
            snippet=snippet,
            snippet_html=_highlight(snippet, terms),
            title_html=_highlight(item.get('title') or '', terms),
        ))

    results.sort(key=lambda result: (TYPE_ORDER.get(result['type'], 99), -_recency(result)))
    return results[:limit]
