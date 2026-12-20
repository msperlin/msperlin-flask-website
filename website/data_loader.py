"""Filesystem JSON loaders, path-traversal guard, and publication cache."""

import json
import os
import re
import unicodedata


def load_data(filename):
    filepath = os.path.join('data', filename)
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_optional_data(filename, default=None):
    filepath = os.path.join('data', filename)
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if default is None else default


def load_data_from_folder(folder_path):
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


_PUBLICATION_CACHE = {'items': None, 'by_slug': None}


def get_publications():
    """All publications, loaded once and enriched with their slug."""
    if _PUBLICATION_CACHE['items'] is None:
        items = load_data_from_folder('publications')
        for item in items:
            item['slug'] = publication_slug(item)
            item['doi'] = item.get('doi') or _doi_from_link(item.get('link', ''))
        _PUBLICATION_CACHE['items'] = items
        _PUBLICATION_CACHE['by_slug'] = {item['slug']: item for item in items}
    return _PUBLICATION_CACHE['items']


def get_publication(slug):
    get_publications()
    return _PUBLICATION_CACHE['by_slug'].get(slug)
