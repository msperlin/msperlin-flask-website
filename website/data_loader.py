"""Filesystem JSON loaders, path-traversal guard, and thread-safe caches."""

import copy
import json
import os
import re
import threading
import unicodedata

_CACHE_LOCK = threading.RLock()
_DATA_CACHE = {}
_FOLDER_CACHE = {}
_PUBLICATION_CACHE = {'items': None, 'by_slug': None}
_WORKING_PAPERS_CACHE = {'items': None}

# Hook set by app.py so caches are bypassed in debug/testing modes.
_bypass_cache = lambda: False


def set_cache_bypass(predicate):
    """Register a zero-arg callable that returns True when caches should be bypassed."""
    global _bypass_cache
    _bypass_cache = predicate or (lambda: False)


def clear_caches():
    """Clear all in-memory data caches (thread-safe)."""
    with _CACHE_LOCK:
        _DATA_CACHE.clear()
        _FOLDER_CACHE.clear()
        _PUBLICATION_CACHE['items'] = None
        _PUBLICATION_CACHE['by_slug'] = None
        _WORKING_PAPERS_CACHE['items'] = None


def load_data(filename):
    if _bypass_cache():
        filepath = os.path.join('data', filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)

    with _CACHE_LOCK:
        if filename not in _DATA_CACHE:
            filepath = os.path.join('data', filename)
            with open(filepath, 'r', encoding='utf-8') as f:
                _DATA_CACHE[filename] = json.load(f)
        return copy.deepcopy(_DATA_CACHE[filename])


def load_optional_data(filename, default=None):
    if _bypass_cache():
        filepath = os.path.join('data', filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {} if default is None else default

    with _CACHE_LOCK:
        if filename not in _DATA_CACHE:
            filepath = os.path.join('data', filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    _DATA_CACHE[filename] = json.load(f)
            except (OSError, ValueError):
                return {} if default is None else default
        return copy.deepcopy(_DATA_CACHE[filename])


def _read_folder_uncached(folder_path):
    data_list = []
    full_path = os.path.join('data', folder_path)
    if not os.path.exists(full_path):
        return []

    for item_name in sorted(os.listdir(full_path)):  # Sort for consistent order
        item_path = os.path.join(full_path, item_name)
        if os.path.isfile(item_path) and item_name.endswith('.json'):
            with open(item_path, 'r', encoding='utf-8') as f:
                item = json.load(f)
                item['filename_stem'] = item_name[:-5]
                data_list.append(item)
        elif os.path.isdir(item_path):
            for sub_filename in sorted(os.listdir(item_path)):
                if sub_filename.endswith('.json'):
                    sub_filepath = os.path.join(item_path, sub_filename)
                    with open(sub_filepath, 'r', encoding='utf-8') as f:
                        item = json.load(f)
                        item['filename_stem'] = sub_filename[:-5]
                        data_list.append(item)
    return data_list


def load_data_from_folder(folder_path):
    if _bypass_cache():
        return _read_folder_uncached(folder_path)

    with _CACHE_LOCK:
        if folder_path not in _FOLDER_CACHE:
            _FOLDER_CACHE[folder_path] = _read_folder_uncached(folder_path)
        return copy.deepcopy(_FOLDER_CACHE[folder_path])


def _safe_subdirectory(root, name):
    """Resolve root/name, returning None if it escapes root (path traversal)."""
    root = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root, name))
    if candidate == root or not candidate.startswith(root + os.sep):
        return None
    return candidate


def slugify(text):
    """ASCII slug: accents removed, non-alphanumerics collapsed to dashes."""
    normalized = unicodedata.normalize('NFKD', text or '')
    ascii_text = normalized.encode('ascii', 'ignore').decode('ascii')
    return re.sub(r'[^a-z0-9]+', '-', ascii_text.lower()).strip('-')


def publication_slug(publication):
    return slugify(publication.get('filename_stem') or publication.get('title', ''))


def _doi_from_link(link):
    """Extract a bare DOI from a publisher/DOI URL, or return ''."""
    if not link:
        return ''
    match = re.search(r'10\.\d{4,9}/[^\s\'"<>]+', link)
    return match.group(0).rstrip('.').rstrip(')') if match else ''


def get_publications():
    """All publications, loaded once and enriched with their slug."""
    with _CACHE_LOCK:
        if _PUBLICATION_CACHE['items'] is None or _bypass_cache():
            items = load_data_from_folder('publications')
            for item in items:
                item['slug'] = publication_slug(item)
                item['doi'] = item.get('doi') or _doi_from_link(item.get('link', ''))
            if not _bypass_cache():
                _PUBLICATION_CACHE['items'] = items
                _PUBLICATION_CACHE['by_slug'] = {item['slug']: item for item in items}
            else:
                # Still keep by_slug in sync for get_publication() in tests/dev
                _PUBLICATION_CACHE['items'] = items
                _PUBLICATION_CACHE['by_slug'] = {item['slug']: item for item in items}
        return _PUBLICATION_CACHE['items']


def get_publication(slug):
    with _CACHE_LOCK:
        get_publications()
        return _PUBLICATION_CACHE['by_slug'].get(slug)


def get_working_papers():
    """All vetted working papers / preprints, sorted newest-first."""
    with _CACHE_LOCK:
        if _WORKING_PAPERS_CACHE['items'] is None or _bypass_cache():
            items = load_data_from_folder('working_papers')
            for item in items:
                item['slug'] = publication_slug(item)
                item['doi'] = item.get('doi') or _doi_from_link(item.get('link', ''))
            items.sort(
                key=lambda x: (int(x.get('year') or 0), (x.get('title') or '').lower()),
                reverse=True,
            )
            if not _bypass_cache():
                _WORKING_PAPERS_CACHE['items'] = items
            else:
                return items
        return copy.deepcopy(_WORKING_PAPERS_CACHE['items'])
