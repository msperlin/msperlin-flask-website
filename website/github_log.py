"""GitHub API, local git log, and data freshness helpers for /site-log."""

import datetime
import json
import os
import re
import subprocess
import threading
import time
import urllib.request

from website.data_loader import load_data_from_folder, load_optional_data

COMMITS_REPO = 'msperlin/msperlin-flask-website'
_COMMITS_LOCK = threading.Lock()
_ACTIONS_LOCK = threading.Lock()
_COMMITS_CACHE = {'commits': None, 'expires': 0.0, 'fetched_at': 0.0, 'stale': False}
_ACTIONS_CACHE = {'actions': None, 'expires': 0.0, 'fetched_at': 0.0, 'stale': False}

_AUTOMATED_COMMIT_RE = re.compile(
    r'^(?:'
    r'update\s+(?:cran|pypi|github|amazon|google\s+scholar|openalex|publications|stats)\b'
    r'|chore\(deps\)|bump\s+|automated\s+'
    r')',
    re.IGNORECASE,
)

_EVENT_LABELS = {
    'schedule': 'Scheduled',
    'push': 'Push',
    'pull_request': 'PR',
    'workflow_dispatch': 'Manual',
}


def _github_headers():
    """Headers for the GitHub API, using GITHUB_TOKEN when available."""
    headers = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/vnd.github+json'}
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        headers['Authorization'] = f'Bearer {token}'
    return headers


def _plural(value, unit):
    return f"{value} {unit}{'s' if value != 1 else ''} ago"


def _parse_iso_datetime(value):
    """Parse an ISO 8601 or YYYY-MM-DD[ HH:MM:SS] string into a UTC datetime."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    try:
        when = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=datetime.timezone.utc)
    return when


def _relative_time(iso_date):
    """Turn an ISO 8601 timestamp into a short human-readable 'x ago' string."""
    when = _parse_iso_datetime(iso_date)
    if when is None:
        return ''
    seconds = max(int((datetime.datetime.now(datetime.timezone.utc) - when).total_seconds()), 0)

    if seconds < 60:
        return 'just now'

    minutes = seconds // 60
    if minutes < 60:
        return _plural(minutes, 'minute')

    hours = minutes // 60
    if hours < 24:
        return _plural(hours, 'hour')

    days = hours // 24
    if days < 30:
        return _plural(days, 'day')

    months = days // 30
    if months < 12:
        return _plural(months, 'month')

    return _plural(days // 365, 'year')


def _format_duration(start_iso, end_iso):
    """Format the elapsed duration between two ISO timestamps (e.g. '1m 12s')."""
    start = _parse_iso_datetime(start_iso)
    end = _parse_iso_datetime(end_iso)
    if start is None or end is None:
        return ''
    seconds = int((end - start).total_seconds())
    if seconds < 0:
        return ''
    if seconds < 60:
        return f'{seconds}s'
    minutes, rem = divmod(seconds, 60)
    if minutes < 60:
        return f'{minutes}m {rem}s' if rem else f'{minutes}m'
    hours, rem_min = divmod(minutes, 60)
    return f'{hours}h {rem_min}m' if rem_min else f'{hours}h'


def is_automated_commit(message):
    """Return True when a commit message looks like a scheduled/bot data update."""
    return bool(_AUTOMATED_COMMIT_RE.search((message or '').strip()))


def _action_state(status, conclusion):
    """Map GitHub Actions status/conclusion into a clean label and CSS modifier."""
    if status and status != 'completed':
        if status == 'in_progress':
            return 'Running', 'pending'
        if status == 'queued':
            return 'Queued', 'pending'
        return status.replace('_', ' ').title(), 'pending'
    if conclusion == 'success':
        return 'Passed', 'ok'
    if conclusion in ('failure', 'timed_out', 'action_required'):
        return 'Failed', 'fail'
    if conclusion == 'cancelled':
        return 'Cancelled', 'neutral'
    if conclusion == 'skipped':
        return 'Skipped', 'neutral'
    label = (conclusion or status or 'Unknown').replace('_', ' ').title()
    return label, 'neutral'


def _commits_from_github(limit):
    """Fetch the latest commits from the public GitHub API."""
    url = f'https://api.github.com/repos/{COMMITS_REPO}/commits?per_page={limit}'
    req = urllib.request.Request(url, headers=_github_headers())
    with urllib.request.urlopen(req, timeout=5) as response:
        data = json.loads(response.read().decode())

    commits = []
    for item in data[:limit]:
        details = item.get('commit', {})
        message_lines = (details.get('message') or '').strip().splitlines()
        subject = message_lines[0] if message_lines else '(no message)'
        date = (details.get('author') or {}).get('date') or (details.get('committer') or {}).get('date', '')
        commits.append({
            'hash': (item.get('sha') or '')[:7],
            'message': subject,
            'date': _relative_time(date),
            'iso_date': date,
            'short_date': date[:10] if date else '',
            'is_automated': is_automated_commit(subject),
            'url': item.get('html_url') or f'https://github.com/{COMMITS_REPO}/commit/{item.get("sha", "")}',
        })
    return commits


def _commits_from_git(limit):
    """Local fallback for development, where .git is available."""
    output = subprocess.check_output(
        ['git', 'log', '-n', str(limit), '--pretty=format:%h|%aI|%s'],
        stderr=subprocess.DEVNULL,
    ).decode('utf-8')

    commits = []
    for line in output.strip().splitlines():
        parts = line.split('|', 2)
        if len(parts) == 3:
            commits.append({
                'hash': parts[0],
                'message': parts[2],
                'date': _relative_time(parts[1]),
                'iso_date': parts[1],
                'short_date': parts[1][:10],
                'is_automated': is_automated_commit(parts[2]),
                'url': f'https://github.com/{COMMITS_REPO}/commit/{parts[0]}',
            })
    return commits


def get_recent_commits(limit=20):
    """Return the latest commits, with thread-safe stale-while-error caching."""
    with _COMMITS_LOCK:
        now = time.time()
        cached = _COMMITS_CACHE['commits']
        if cached is not None and now < _COMMITS_CACHE['expires'] and len(cached) >= limit:
            return cached[:limit]

        commits = []
        for fetch in (_commits_from_github, _commits_from_git):
            try:
                commits = fetch(limit)
            except Exception:
                commits = []
            if commits:
                break

        if commits:
            _COMMITS_CACHE['commits'] = commits
            _COMMITS_CACHE['fetched_at'] = now
            _COMMITS_CACHE['stale'] = False
            _COMMITS_CACHE['expires'] = now + 600
            return commits[:limit]

        if cached:
            _COMMITS_CACHE['stale'] = True
            _COMMITS_CACHE['expires'] = now + 60
            return cached[:limit]

        _COMMITS_CACHE['commits'] = []
        _COMMITS_CACHE['stale'] = False
        _COMMITS_CACHE['expires'] = now + 60
        return []


def get_recent_actions(limit=30):
    """Return recent GitHub Actions runs, with thread-safe stale-while-error caching."""
    with _ACTIONS_LOCK:
        now = time.time()
        cached = _ACTIONS_CACHE['actions']
        if cached is not None and now < _ACTIONS_CACHE['expires'] and len(cached) >= limit:
            return cached[:limit]

        actions = []
        try:
            url = f'https://api.github.com/repos/{COMMITS_REPO}/actions/runs?per_page={limit}'
            req = urllib.request.Request(url, headers=_github_headers())
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
            for run in data.get('workflow_runs', [])[:limit]:
                created_iso = run.get('created_at', '')
                started_iso = run.get('run_started_at') or created_iso
                updated_iso = run.get('updated_at', '')
                status = run.get('status') or ''
                conclusion = run.get('conclusion')
                state_label, state_class = _action_state(status, conclusion)
                event = run.get('event') or ''
                actions.append({
                    'name': run.get('name') or 'Workflow',
                    'status': status,
                    'conclusion': conclusion,
                    'state_label': state_label,
                    'state_class': state_class,
                    'event': event,
                    'event_label': _EVENT_LABELS.get(event, event.replace('_', ' ').title() if event else ''),
                    'created_at': created_iso[:10],
                    'iso_date': created_iso,
                    'relative_time': _relative_time(created_iso),
                    'duration': _format_duration(started_iso, updated_iso) if status == 'completed' else '',
                    'html_url': run.get('html_url'),
                })
        except Exception:
            actions = []

        if actions:
            _ACTIONS_CACHE['actions'] = actions
            _ACTIONS_CACHE['fetched_at'] = now
            _ACTIONS_CACHE['stale'] = False
            _ACTIONS_CACHE['expires'] = now + 600
            return actions[:limit]

        if cached:
            _ACTIONS_CACHE['stale'] = True
            _ACTIONS_CACHE['expires'] = now + 60
            return cached[:limit]

        _ACTIONS_CACHE['actions'] = []
        _ACTIONS_CACHE['stale'] = False
        _ACTIONS_CACHE['expires'] = now + 60
        return []


def normalize_commits(commits):
    """Fill derived fields on commit dicts (including minimal test fixtures)."""
    normalized = []
    site_count = 0
    auto_count = 0
    for item in commits or []:
        entry = dict(item)
        message = entry.get('message', '')
        auto = entry.get('is_automated')
        if auto is None:
            auto = is_automated_commit(message)
        entry['is_automated'] = bool(auto)
        iso_date = entry.get('iso_date', '')
        entry['short_date'] = entry.get('short_date') or (iso_date[:10] if iso_date else '')
        if not entry.get('date') and iso_date:
            entry['date'] = _relative_time(iso_date)
        if entry['is_automated']:
            auto_count += 1
        else:
            site_count += 1
        normalized.append(entry)
    return normalized, site_count, auto_count


def summarize_workflows(actions):
    """Normalize action runs and group latest status per workflow name."""
    normalized = []
    latest_by_name = {}
    for item in actions or []:
        entry = dict(item)
        status = entry.get('status') or ''
        conclusion = entry.get('conclusion')
        if not entry.get('state_label') or not entry.get('state_class'):
            label, cls = _action_state(status, conclusion)
            entry['state_label'] = label
            entry['state_class'] = cls
        iso_date = entry.get('iso_date') or entry.get('created_at', '')
        entry['iso_date'] = iso_date
        entry['created_at'] = (entry.get('created_at') or iso_date)[:10]
        if not entry.get('relative_time') and iso_date:
            entry['relative_time'] = _relative_time(iso_date)
        event = entry.get('event') or ''
        if not entry.get('event_label') and event:
            entry['event_label'] = _EVENT_LABELS.get(event, event.replace('_', ' ').title())
        normalized.append(entry)

        name = entry.get('name') or 'Workflow'
        if name not in latest_by_name:
            latest_by_name[name] = entry

    workflows = list(latest_by_name.values())
    passing = sum(1 for w in workflows if w.get('state_class') == 'ok')
    return normalized, workflows, passing, len(workflows)


def _latest_package_timestamp(folder):
    """Return the newest updated_at timestamp across JSON files in a code folder."""
    latest = ''
    for item in load_data_from_folder(folder):
        ts = (item.get('updated_at') or '').strip()
        if ts and ts > latest:
            latest = ts
    return latest


def get_data_freshness():
    """Collect last-sync timestamps for the site's automated local data pipelines."""
    gscholar = load_optional_data('stats/gscholar.json') or {}
    openalex = load_optional_data('stats/openalex.json') or {}
    amazon = load_optional_data('stats/amazon_books.json') or {}
    cran_ts = _latest_package_timestamp('code/r')
    pypi_ts = _latest_package_timestamp('code/python')

    raw_sources = [
        ('Google Scholar Metrics', gscholar.get('date_retrieval', ''), 'Manual', '/publications'),
        ('OpenAlex Citations', openalex.get('date_retrieval', ''), 'Weekly', '/publications/charts'),
        ('Amazon Book Ratings', amazon.get('date_retrieval', ''), 'Weekly', '/books'),
        ('CRAN Package Downloads', cran_ts, 'Weekly', '/code/r'),
        ('PyPI Package Downloads', pypi_ts, 'Weekly', '/code/python'),
    ]

    sources = []
    for name, raw_date, cadence, endpoint in raw_sources:
        short_date = raw_date[:10] if raw_date else ''
        sources.append({
            'name': name,
            'date': short_date or 'Unknown',
            'iso_date': raw_date,
            'relative_time': _relative_time(raw_date) if raw_date else '',
            'cadence': cadence,
            'endpoint': endpoint,
        })
    return sources


def get_cache_status():
    """Report whether GitHub data is currently served from a stale cache."""
    with _COMMITS_LOCK, _ACTIONS_LOCK:
        stale = bool(_COMMITS_CACHE.get('stale') or _ACTIONS_CACHE.get('stale'))
        timestamps = [
            ts for ts in (_COMMITS_CACHE.get('fetched_at', 0.0), _ACTIONS_CACHE.get('fetched_at', 0.0))
            if ts
        ]
    fetched_at = max(timestamps) if timestamps else 0.0
    fetched_rel = ''
    if fetched_at:
        iso = datetime.datetime.fromtimestamp(fetched_at, tz=datetime.timezone.utc).isoformat()
        fetched_rel = _relative_time(iso)
    return {
        'is_stale': stale,
        'fetched_relative': fetched_rel,
    }
