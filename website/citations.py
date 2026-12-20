"""Citation formatting helpers (BibTeX, RIS, APA, ABNT, Chicago)."""

import datetime

from website.data_loader import _doi_from_link, slugify


def _bib_escape(value):
    """Keep generated BibTeX syntactically valid."""
    return (value or '').replace('{', '(').replace('}', ')').strip()


def bibtex_for(publication):
    """BibTeX entry for one publication, shared by the modal and .bib route."""
    authors = publication.get('authors', '')
    first_author = (authors.split(',')[0] or '').strip().split(' ')
    key = (slugify(first_author[-1]) if first_author else 'perlin')
    key += str(publication.get('year', ''))

    fields = [
        ('title', _bib_escape(publication.get('title'))),
        ('author', _bib_escape(authors)),
        ('journal', _bib_escape(publication.get('journal') or publication.get('publication'))),
        ('year', _bib_escape(publication.get('year'))),
    ]
    if publication.get('doi'):
        fields.append(('doi', _bib_escape(publication['doi'])))
    if publication.get('issn'):
        fields.append(('issn', _bib_escape(publication['issn'])))
    if publication.get('link'):
        fields.append(('url', _bib_escape(publication['link'])))

    body = ',\n'.join(f'  {name} = {{{value}}}' for name, value in fields if value)
    return f'@article{{{key},\n{body}\n}}\n'


def ris_for(publication):
    """RIS (EndNote / Zotero / Mendeley) entry for one publication."""
    lines = ['TY  - JOUR']
    title = (publication.get('title') or '').strip()
    if title:
        lines.append(f'TI  - {title}')
    for author in (publication.get('authors') or '').split(','):
        author = author.strip()
        if author:
            lines.append(f'AU  - {author}')
    journal = (publication.get('journal') or publication.get('publication') or '').strip()
    if journal:
        lines.append(f'JO  - {journal}')
    year = str(publication.get('year') or '').strip()
    if year:
        lines.append(f'PY  - {year}')
    if publication.get('issn'):
        lines.append(f"SN  - {publication['issn'].strip()}")
    if publication.get('doi'):
        lines.append(f"DO  - {publication['doi'].strip()}")
    if publication.get('link'):
        lines.append(f"UR  - {publication['link'].strip()}")
    abstract = (publication.get('abstract') or '').strip()
    if abstract:
        lines.append(f'AB  - {abstract}')
    lines.append('ER  - ')
    return '\n'.join(lines) + '\n'


def _author_names(record):
    return [name.strip() for name in (record.get('authors') or '').split(',') if name.strip()]


def _split_name(name):
    parts = name.split()
    if not parts:
        return '', ''
    return parts[-1], ' '.join(parts[:-1])


def _initials(given):
    return ' '.join(part[0] + '.' for part in given.split() if part)


def _record_year(record):
    return str(record.get('year') or '').strip()


def _record_journal(record):
    return (record.get('journal') or record.get('publication') or '').strip()


def _record_doi(record):
    return (record.get('doi') or _doi_from_link(record.get('link', '')) or '').strip()


def _record_doi_url(record):
    doi = _record_doi(record)
    return f'https://doi.org/{doi}' if doi else ''


def _with_period(text):
    """Append a final period unless the text already ends with one."""
    text = (text or '').strip()
    if not text:
        return ''
    return text if text.endswith('.') else text + '.'


def format_apa(record):
    """APA 7th-edition style reference."""
    formatted = []
    for name in _author_names(record):
        surname, given = _split_name(name)
        formatted.append(f'{surname}, {_initials(given)}'.strip().rstrip(','))
    if not formatted:
        authors = ''
    elif len(formatted) == 1:
        authors = formatted[0]
    elif len(formatted) == 2:
        authors = f'{formatted[0]}, & {formatted[1]}'
    else:
        authors = ', '.join(formatted[:-1]) + f', & {formatted[-1]}'

    year = _record_year(record)
    title = (record.get('title') or '').strip()
    source = _record_journal(record)
    volume = (record.get('volume') or '').strip()
    issue = (record.get('issue') or '').strip()
    pages = (record.get('pages') or '').strip()
    if volume:
        source += f', {volume}'
        if issue:
            source += f'({issue})'
    if pages:
        source += f', {pages}'

    parts = []
    if authors:
        parts.append(f'{authors} ({year}).' if year else _with_period(authors))
    elif year:
        parts.append(f'({year}).')
    if title:
        parts.append(_with_period(title))
    if source:
        parts.append(_with_period(source))
    doi = _record_doi_url(record)
    if doi:
        parts.append(doi)
    return ' '.join(parts)


def format_abnt(record):
    """ABNT NBR 6023 style reference."""
    formatted = []
    for name in _author_names(record):
        surname, given = _split_name(name)
        formatted.append(f'{surname.upper()}, {given}'.strip().rstrip(','))
    authors = '; '.join(formatted)
    year = _record_year(record)
    title = (record.get('title') or '').strip()
    source = _record_journal(record)
    volume = (record.get('volume') or '').strip()
    issue = (record.get('issue') or '').strip()
    pages = (record.get('pages') or '').strip()

    if volume:
        source += f', v. {volume}'
    if issue:
        source += f', n. {issue}'
    if pages:
        source += f', p. {pages}'
    if year:
        source += f', {year}'

    parts = []
    if authors:
        parts.append(_with_period(authors))
    if title:
        parts.append(_with_period(title))
    if source:
        parts.append(_with_period(source))
    doi = _record_doi_url(record)
    if doi:
        parts.append(f'Disponível em: {doi}.')
    return ' '.join(parts)


def format_chicago(record):
    """Chicago author-date style reference."""
    formatted = []
    for index, name in enumerate(_author_names(record)):
        surname, given = _split_name(name)
        if index == 0:
            formatted.append(f'{surname}, {given}'.strip().rstrip(','))
        else:
            formatted.append(f'{given} {surname}'.strip())
    if not formatted:
        authors = ''
    elif len(formatted) == 1:
        authors = formatted[0]
    elif len(formatted) == 2:
        authors = f'{formatted[0]}, and {formatted[1]}'
    else:
        authors = ', '.join(formatted[:-1]) + f', and {formatted[-1]}'

    year = _record_year(record)
    title = (record.get('title') or '').strip()
    source = _record_journal(record)
    volume = (record.get('volume') or '').strip()
    issue = (record.get('issue') or '').strip()
    pages = (record.get('pages') or '').strip()
    if volume:
        source += f' {volume}'
    if issue:
        source += f' ({issue})'
    if pages:
        source += f': {pages}'

    parts = []
    if authors:
        parts.append(_with_period(authors))
    if year:
        parts.append(year + '.')
    if title:
        parts.append(f'"{title}."')
    if source:
        parts.append(_with_period(source))
    doi = _record_doi_url(record)
    if doi:
        parts.append(doi + '.')
    return ' '.join(parts)


def citation_strings(record):
    """All citation formats used by the cite modal and detail pages."""
    return {
        'bibtex': bibtex_for(record),
        'apa': format_apa(record),
        'abnt': format_abnt(record),
        'chicago': format_chicago(record),
        'doi': _record_doi(record),
        'doi_url': _record_doi_url(record),
    }


def bibtex_for_book(book):
    year = _bib_escape(str(book.get('year') or ''))
    fields = [
        ('author', 'Perlin, Marcelo S.'),
        ('title', _bib_escape(book.get('title'))),
        ('year', year),
        ('publisher', _bib_escape(book.get('publisher'))),
    ]
    if book.get('link_amazon'):
        fields.append(('url', book['link_amazon']))
    body = ',\n'.join(f'  {name} = {{{value}}}' for name, value in fields if value)
    return f'@book{{perlin{year},\n{body}\n}}\n'


def _package_year(pkg):
    for field in ('date_of_submission', 'github_last_push', 'updated_at'):
        val = str(pkg.get(field) or '').strip()
        if len(val) >= 4 and val[:4].isdigit():
            return val[:4]
    return str(datetime.date.today().year)


def bibtex_for_package(pkg, canonical_url=''):
    key = 'perlin_' + slugify(pkg['display_name']).replace('-', '_')
    year = _package_year(pkg)
    desc = ' '.join((pkg.get('description') or '').split())
    title = f"{pkg['display_name']}: {desc}" if desc else pkg['display_name']
    if pkg['ecosystem'] == 'r':
        note = 'R package'
    elif pkg['is_mcp']:
        note = 'Python Model Context Protocol (MCP) server'
    else:
        note = 'Python package'
    target_url = pkg.get('link') or pkg.get('github_url') or canonical_url
    fields = [
        ('author', 'Perlin, Marcelo S.'),
        ('title', _bib_escape(title)),
        ('year', year),
        ('note', note),
        ('url', target_url),
    ]
    body = ',\n'.join(f'  {name} = {{{value}}}' for name, value in fields if value)
    return f'@manual{{{key},\n{body}\n}}\n'


def bibtex_for_dataset(dataset):
    key = slugify(dataset.get('name') or dataset.get('title') or 'dataset')
    fields = [
        ('author', 'Perlin, Marcelo S.'),
        ('title', _bib_escape(dataset.get('title') or dataset.get('name'))),
    ]
    if dataset.get('version'):
        fields.append(('version', _bib_escape(dataset['version'])))
    if dataset.get('link'):
        fields.append(('url', dataset['link']))
    if dataset.get('doi'):
        fields.append(('doi', dataset['doi']))
    body = ',\n'.join(f'  {name} = {{{value}}}' for name, value in fields if value)
    return f'@misc{{{key},\n{body}\n}}\n'
