"""Full-site search ranking, snippet extraction, and XSS-safe highlighting."""

import re
import unicodedata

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
    'Consulting': 9,
    'Press': 10,
    'CV': 11,
}


def _fold(text):
    """Lowercase and strip diacritics via NFKD ASCII folding."""
    normalized = unicodedata.normalize('NFKD', str(text or ''))
    return normalized.encode('ascii', 'ignore').decode('ascii').lower()


def _fold_with_map(text):
    """Return (folded_ascii_str, orig_index_map) mapping each folded char to its original index."""
    raw = str(text or '')
    folded_chars = []
    orig_indices = []
    for idx, ch in enumerate(raw):
        folded = unicodedata.normalize('NFKD', ch).encode('ascii', 'ignore').decode('ascii').lower()
        for fch in folded:
            folded_chars.append(fch)
            orig_indices.append(idx)
    return ''.join(folded_chars), orig_indices


def _index_text(*parts):
    """Flatten heterogeneous fields (str, int, None) into searchable text."""
    return ' '.join(str(part) for part in parts if part)


def _recency(item):
    """Numeric date used to sort results newest-first within a content type."""
    digits = re.sub(r'\D', '', item.get('date') or '')[:8]
    return int(digits) if digits else 0


def _highlight(text, terms):
    """Escape `text` and wrap accent-insensitive matches of `terms` in <mark> (XSS-safe)."""
    raw = str(text or '')
    eligible = [_fold(t) for t in terms if len(_fold(t)) >= 2]
    if not eligible or not raw:
        return escape(raw)

    folded, orig_map = _fold_with_map(raw)
    if not folded:
        return escape(raw)

    pattern = re.compile('|'.join(re.escape(t) for t in eligible))
    spans = []
    for match in pattern.finditer(folded):
        start_orig = orig_map[match.start()]
        end_orig = orig_map[match.end() - 1] + 1
        if spans and start_orig <= spans[-1][1]:
            spans[-1] = (spans[-1][0], max(spans[-1][1], end_orig))
        else:
            spans.append((start_orig, end_orig))

    if not spans:
        return escape(raw)

    parts = []
    cursor = 0
    for start, end in spans:
        if start > cursor:
            parts.append(str(escape(raw[cursor:start])))
        parts.append('<mark>' + str(escape(raw[start:end])) + '</mark>')
        cursor = end
    if cursor < len(raw):
        parts.append(str(escape(raw[cursor:])))
    return Markup(''.join(parts))


def match_index(index_items, query, limit=200):
    """Accent-insensitive AND search over index_items, with a short highlighted snippet."""
    terms = [t for t in re.split(r'\s+', _fold(query).strip()) if t]
    if not terms:
        return []

    results = []
    for item in index_items:
        raw_text = item['text']
        haystack, orig_map = _fold_with_map(raw_text)
        if not all(term in haystack for term in terms):
            continue

        # Skip the title when choosing the snippet: repeating it right below the
        # heading adds no information.
        folded_title_len = len(_fold(item.get('title') or ''))
        position = haystack.find(terms[0])
        if 0 <= position < folded_title_len:
            later = haystack.find(terms[0], folded_title_len)
            if later >= 0:
                position = later

        snippet = ''
        if position >= 0 and position < len(orig_map):
            orig_pos = orig_map[position]
            start = max(orig_pos - 60, 0)
            end = min(start + 240, len(raw_text))
            snippet = (
                ('…' if start else '')
                + raw_text[start:end].strip()
                + ('…' if end < len(raw_text) else '')
            )

        results.append(dict(
            item,
            snippet=snippet,
            snippet_html=_highlight(snippet, terms),
            title_html=_highlight(item.get('title') or '', terms),
        ))

    results.sort(key=lambda result: (TYPE_ORDER.get(result['type'], 99), -_recency(result)))
    return results[:limit]
