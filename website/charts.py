"""Chart.js JSON payload builders for publications, citations, and downloads."""

import datetime
import json
import urllib.parse

CHART_COLORS = ['#1d4ed8', '#8b5cf6', '#06b6d4', '#f59e0b', '#10b981', '#ef4444']


class ChartPayload(str):
    """JSON string payload that also carries structured rows for no-JS HTML tables."""

    def __new__(cls, payload_dict, rows=None):
        instance = super().__new__(cls, json.dumps(payload_dict))
        instance.rows = rows or []
        return instance


def _publications_by_year_chart(publications_data):
    """Bar chart of publications per year in chronological order."""
    counts = {}
    for pub in publications_data:
        yr = str(pub.get('year') or '').strip()
        if yr:
            counts[yr] = counts.get(yr, 0) + 1
    years_asc = sorted(counts.keys())
    values = [counts[y] for y in years_asc]
    urls = [f"/publications?year={urllib.parse.quote(y)}" for y in years_asc]
    rows = [{'label': y, 'value': counts[y], 'url': url}
            for y, url in zip(years_asc, urls)]
    return ChartPayload({
        "type": "bar",
        "urls": urls,
        "data": {
            "labels": years_asc,
            "datasets": [{
                "label": "Publications",
                "data": values,
            }],
        },
        "options": {
            "scales": {"y": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def _citations_per_year_chart(openalex_stats):
    """Bar chart of annual citations from OpenAlex."""
    cites_per_year = (openalex_stats or {}).get('cites_per_year') or {}
    if not isinstance(cites_per_year, dict) or len(cites_per_year) < 2:
        return None

    years = sorted(str(year) for year in cites_per_year)
    values = [int(cites_per_year.get(year, 0)) for year in years]
    rows = [{'label': y, 'value': v} for y, v in zip(years, values)]
    return ChartPayload({
        "type": "bar",
        "data": {
            "labels": years,
            "datasets": [{
                "label": "Citations per year (OpenAlex)",
                "data": values,
            }],
        },
        "options": {
            "scales": {"y": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def _cumulative_citations_chart(openalex_stats):
    """Line chart of cumulative citations over time from OpenAlex."""
    cites_per_year = (openalex_stats or {}).get('cites_per_year') or {}
    if not isinstance(cites_per_year, dict) or len(cites_per_year) < 2:
        return None

    years = sorted(str(year) for year in cites_per_year)
    running = 0
    cumulative = []
    for year in years:
        running += int(cites_per_year.get(year, 0))
        cumulative.append(running)

    rows = [{'label': y, 'value': v} for y, v in zip(years, cumulative)]
    return ChartPayload({
        "type": "line",
        "data": {
            "labels": years,
            "datasets": [{
                "label": "Cumulative citations (OpenAlex)",
                "data": cumulative,
            }],
        },
        "options": {
            "scales": {"y": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def _research_topics_chart(publications_data, limit=8):
    """Horizontal bar chart of most frequent OpenAlex research topics."""
    counts = {}
    for pub in publications_data:
        for topic in pub.get('topics') or []:
            label = str(topic or '').strip()
            if not label:
                continue
            label = label[0].upper() + label[1:]
            counts[label] = counts.get(label, 0) + 1
    if not counts:
        return None

    top = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    labels = [label for label, _ in top]
    values = [count for _, count in top]
    urls = [f"/publications?q={urllib.parse.quote(label)}" for label in labels]
    rows = [{'label': label, 'value': count, 'url': url}
            for (label, count), url in zip(top, urls)]
    return ChartPayload({
        "type": "bar",
        "urls": urls,
        "data": {
            "labels": labels,
            "datasets": [{
                "label": "Publications",
                "data": values,
            }],
        },
        "options": {
            "indexAxis": "y",
            "scales": {"x": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def _top_journals_chart(publications_data, limit=8):
    """Horizontal bar chart of journals with the most publications."""
    counts = {}
    for pub in publications_data:
        journal = (pub.get('journal') or pub.get('publication') or '').strip()
        if not journal:
            continue
        if journal.endswith(' (Impresso)'):
            journal = journal[:-len(' (Impresso)')].strip()
        counts[journal] = counts.get(journal, 0) + 1
    if not counts:
        return None

    top = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    labels = [
        (name[:47].rsplit(' ', 1)[0] + '…') if len(name) > 48 else name
        for name, _ in top
    ]
    urls = [f"/publications?q={urllib.parse.quote(name)}" for name, _ in top]
    rows = [{'label': name, 'value': count, 'url': url}
            for (name, count), url in zip(top, urls)]
    return ChartPayload({
        "type": "bar",
        "urls": urls,
        "data": {
            "labels": labels,
            "datasets": [{
                "label": "Publications",
                "data": [count for _, count in top],
            }],
        },
        "options": {
            "indexAxis": "y",
            "scales": {"x": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def _top_cited_publications_chart(publications_data, limit=10):
    """Horizontal bar chart of the most-cited publications (OpenAlex)."""
    scored = []
    for pub in publications_data:
        cites = pub.get('cited_by_count_openalex')
        if cites is None:
            cites = pub.get('cited_by_count') or 0
        if cites > 0:
            scored.append((int(cites), pub))
    if not scored:
        return None

    scored.sort(key=lambda pair: (pair[0], int(pair[1].get('year') or 0)), reverse=True)
    top = scored[:limit]

    labels = []
    data = []
    urls = []
    rows = []
    for cites, pub in top:
        full_title = (pub.get('title') or '').strip()
        title = full_title
        if len(title) > 48:
            title = title[:47].rsplit(' ', 1)[0] + '…'
        year = str(pub.get('year') or '').strip()
        labels.append(f"{title} ({year})" if year else title)
        data.append(cites)
        slug = pub.get('slug') or ''
        url = f"/publications/{urllib.parse.quote(slug)}" if slug else ''
        urls.append(url)
        rows.append({
            'label': f"{full_title} ({year})" if year else full_title,
            'value': cites,
            'url': url,
        })

    return ChartPayload({
        "type": "bar",
        "urls": urls,
        "data": {
            "labels": labels,
            "datasets": [{
                "label": "Citations (OpenAlex)",
                "data": data,
            }],
        },
        "options": {
            "indexAxis": "y",
            "scales": {"x": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    }, rows=rows)


def download_trend_chart(items, name_field):
    """Line chart of monthly downloads per package, from the recorded history.

    Returns None until the update scripts have collected at least two months,
    so the template can simply omit the card.
    """
    with_history = [item for item in items if item.get('history')]
    months = sorted({entry.get('date') for item in with_history
                     for entry in item['history'] if entry.get('date')})
    if len(months) < 2:
        return None

    top = sorted(with_history, key=lambda x: int(x.get('number_of_downloads') or 0),
                 reverse=True)[:6]

    def month_label(stamp):
        try:
            return datetime.date.fromisoformat(stamp + '-01').strftime('%b %Y')
        except ValueError:
            return stamp

    datasets = []
    for item in top:
        by_month = {entry['date']: entry.get('downloads_last_month', 0)
                    for entry in item['history']}
        datasets.append({
            'label': item.get(name_field, ''),
            'data': [by_month.get(month) for month in months],
        })

    return json.dumps({
        'type': 'line',
        'data': {'labels': [month_label(m) for m in months], 'datasets': datasets},
        'options': {
            'scales': {'y': {'beginAtZero': True}},
            'plugins': {'legend': {'display': True}},
        },
    })
