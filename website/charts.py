"""Chart.js JSON payload builders for publications, citations, and downloads."""

import datetime
import json

CHART_COLORS = ['#1d4ed8', '#8b5cf6', '#06b6d4', '#f59e0b', '#10b981', '#ef4444']


def _publications_by_year_chart(publications_data):
    """Bar chart of publications per year in chronological order."""
    counts = {}
    for pub in publications_data:
        yr = str(pub.get('year') or '').strip()
        if yr:
            counts[yr] = counts.get(yr, 0) + 1
    years_asc = sorted(counts.keys())
    return json.dumps({
        "type": "bar",
        "data": {
            "labels": years_asc,
            "datasets": [{
                "label": "Publications",
                "data": [counts[y] for y in years_asc],
            }],
        },
        "options": {
            "scales": {"y": {"beginAtZero": True, "ticks": {"precision": 0}}},
        },
    })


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
    for index, item in enumerate(top):
        by_month = {entry['date']: entry.get('downloads_last_month', 0)
                    for entry in item['history']}
        datasets.append({
            'label': item.get(name_field, ''),
            'data': [by_month.get(month) for month in months],
            'borderColor': CHART_COLORS[index % len(CHART_COLORS)],
            'backgroundColor': CHART_COLORS[index % len(CHART_COLORS)],
        })

    return json.dumps({
        'type': 'line',
        'data': {'labels': [month_label(m) for m in months], 'datasets': datasets},
        'options': {
            'scales': {'y': {'beginAtZero': True}},
            'plugins': {'legend': {'display': True}},
        },
    })
