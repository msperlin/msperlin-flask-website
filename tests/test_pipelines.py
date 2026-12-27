"""Unit tests for hardened data-update pipelines, HTTP/atomic helpers, and container/CI invariants.

All tests are strictly network-free.
"""

import io
import json
import os
import urllib.error
from pathlib import Path

import pytest

from scripts import _http
from scripts import update_amazon_stats
from scripts import update_cran_downloads
from scripts import update_pypi_downloads

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


# ---------------------------------------------------------------------------
# scripts/_http.py
# ---------------------------------------------------------------------------

def test_fetch_text_retries_transient_error_and_uses_timeout(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout=None):
        calls.append((req.full_url, timeout))
        if len(calls) < 3:
            raise urllib.error.URLError("temporary failure")
        return _FakeResponse(b'{"ok": true}')

    monkeypatch.setattr(_http.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(_http.time, "sleep", lambda _: None)

    result = _http.fetch_json("https://example.test/api")
    assert result == {"ok": True}
    assert len(calls) == 3
    assert all(timeout == 15 for _, timeout in calls)


def test_fetch_text_does_not_retry_404(monkeypatch):
    attempts = 0

    def fake_urlopen(req, timeout=None):
        nonlocal attempts
        attempts += 1
        raise urllib.error.HTTPError(
            req.full_url, 404, "Not Found", hdrs=None, fp=io.BytesIO(b"")
        )

    monkeypatch.setattr(_http.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(_http.time, "sleep", lambda _: None)

    with pytest.raises(urllib.error.HTTPError) as exc_info:
        _http.fetch_text("https://example.test/missing", retries=3)
    assert exc_info.value.code == 404
    assert attempts == 1


def test_atomic_write_json_writes_cleanly_and_cleans_up_on_error(tmp_path):
    target = tmp_path / "pkg.json"
    _http.atomic_write_json(target, {"downloads": 42})

    assert json.loads(target.read_text(encoding="utf-8")) == {"downloads": 42}
    assert [p.name for p in tmp_path.iterdir()] == ["pkg.json"]

    # Attempting to serialize invalid data must leave the original file intact
    # and clean up any temporary file.
    with pytest.raises(TypeError):
        _http.atomic_write_json(target, {"bad": object()})

    assert json.loads(target.read_text(encoding="utf-8")) == {"downloads": 42}
    assert [p.name for p in tmp_path.iterdir()] == ["pkg.json"]


# ---------------------------------------------------------------------------
# scripts/update_cran_downloads.py
# ---------------------------------------------------------------------------

def test_cran_fetch_returns_none_on_failure_never_zero(monkeypatch):
    def fail_fetch(url, **kwargs):
        assert kwargs.get("timeout") == 15
        raise urllib.error.URLError("cranlogs down")

    monkeypatch.setattr(update_cran_downloads, "fetch_json", fail_fetch)

    assert update_cran_downloads.fetch_cran_downloads("BatchGetSymbols", "2012-10-01", "2026-01-01") is None
    assert update_cran_downloads.fetch_cran_downloads_last_month("BatchGetSymbols") is None


def test_cran_fetch_returns_zero_when_api_reports_zero(monkeypatch):
    monkeypatch.setattr(
        update_cran_downloads,
        "fetch_json",
        lambda url, **kwargs: [{"downloads": 0}],
    )
    assert update_cran_downloads.fetch_cran_downloads_last_month("SomePkg") == 0
    assert update_cran_downloads.fetch_cran_downloads("SomePkg", "2012-10-01", "2026-01-01") == 0


def test_cran_main_skips_overwrite_on_failure(tmp_path, monkeypatch):
    original = {
        "title": "BatchGetSymbols",
        "date_of_submission": "2016-01-01",
        "number_of_downloads": 1234,
        "downloads_last_month": 1234,
        "total_downloads": 99999,
        "updated_at": "2026-01-01 00:00:00",
        "history": [{"date": "2026-01", "downloads_last_month": 1234, "total_downloads": 99999}],
    }
    pkg_file = tmp_path / "BatchGetSymbols.json"
    pkg_file.write_text(json.dumps(original, indent=4), encoding="utf-8")

    # Partial failure: last-month succeeds, total fails -> must NOT overwrite.
    monkeypatch.setattr(update_cran_downloads, "fetch_cran_downloads_last_month", lambda name: 1500)
    monkeypatch.setattr(update_cran_downloads, "fetch_cran_downloads", lambda name, s, e: None)

    update_cran_downloads.main(target_dir=str(tmp_path))

    after = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert after == original


def test_cran_main_updates_atomically_on_success(tmp_path, monkeypatch):
    original = {
        "title": "BatchGetSymbols",
        "date_of_submission": "2016-01-01",
        "number_of_downloads": 1234,
        "downloads_last_month": 1234,
        "total_downloads": 99999,
        "history": [],
    }
    pkg_file = tmp_path / "BatchGetSymbols.json"
    pkg_file.write_text(json.dumps(original, indent=4), encoding="utf-8")

    monkeypatch.setattr(update_cran_downloads, "fetch_cran_downloads_last_month", lambda name: 2000)
    monkeypatch.setattr(update_cran_downloads, "fetch_cran_downloads", lambda name, s, e: 105000)

    update_cran_downloads.main(target_dir=str(tmp_path))

    after = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert after["number_of_downloads"] == 2000
    assert after["downloads_last_month"] == 2000
    assert after["total_downloads"] == 105000
    assert len(after["history"]) == 1
    assert after["history"][0]["total_downloads"] == 105000


# ---------------------------------------------------------------------------
# scripts/update_pypi_downloads.py
# ---------------------------------------------------------------------------

def test_pypi_main_skips_overwrite_on_failure(tmp_path, monkeypatch):
    original = {
        "name": "py-pkg",
        "pypi_link": "https://pypi.org/project/py-pkg/",
        "number_of_downloads": 500,
        "downloads_last_month": 500,
        "total_downloads": 5000,
        "updated_at": "2026-01-01 00:00:00",
        "history": [{"date": "2026-01", "downloads_last_month": 500, "total_downloads": 5000}],
    }
    pkg_file = tmp_path / "py_pkg.json"
    pkg_file.write_text(json.dumps(original, indent=4), encoding="utf-8")

    def fail_fetch(url, **kwargs):
        assert kwargs.get("timeout") == 15
        raise urllib.error.URLError("pypistats down")

    monkeypatch.setattr(update_pypi_downloads, "fetch_json", fail_fetch)

    update_pypi_downloads.main(target_dir=str(tmp_path))

    after = json.loads(pkg_file.read_text(encoding="utf-8"))
    assert after == original


# ---------------------------------------------------------------------------
# scripts/update_amazon_stats.py
# ---------------------------------------------------------------------------

def test_amazon_all_captcha_or_fail_does_not_bump_date_retrieval(tmp_path, monkeypatch):
    books_dir = tmp_path / "books"
    books_dir.mkdir()
    (books_dir / "book_a.json").write_text(
        json.dumps({"title": "Book A", "link_amazon": "https://amazon.example/a"}),
        encoding="utf-8",
    )
    (books_dir / "book_b.json").write_text(
        json.dumps({"title": "Book B", "link_amazon": "https://amazon.example/b"}),
        encoding="utf-8",
    )

    output_file = tmp_path / "amazon_books.json"
    existing = {
        "books": {
            "book_a": {"rating": 4.8, "ratings_count": 120, "title": "Book A"},
        },
        "date_retrieval": "2025-12-01",
    }
    output_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    def fake_fetch(url, **kwargs):
        if url.endswith("/a"):
            return "<html>Type the characters you see below</html>"
        raise urllib.error.URLError("network error")

    monkeypatch.setattr(update_amazon_stats, "fetch_text", fake_fetch)

    update_amazon_stats.main(books_dir=books_dir, output_file=output_file, delay=0)

    after = json.loads(output_file.read_text(encoding="utf-8"))
    assert after["date_retrieval"] == "2025-12-01"
    assert after["books"] == existing["books"]


def test_amazon_partial_success_updates_date_retrieval_and_preserves_cached(tmp_path, monkeypatch):
    books_dir = tmp_path / "books"
    books_dir.mkdir()
    (books_dir / "book_a.json").write_text(
        json.dumps({"title": "Book A", "link_amazon": "https://amazon.example/a"}),
        encoding="utf-8",
    )
    (books_dir / "book_b.json").write_text(
        json.dumps({"title": "Book B", "link_amazon": "https://amazon.example/b"}),
        encoding="utf-8",
    )

    output_file = tmp_path / "amazon_books.json"
    existing = {
        "books": {
            "book_b": {"rating": 4.5, "ratings_count": 50, "title": "Book B"},
        },
        "date_retrieval": "2025-12-01",
    }
    output_file.write_text(json.dumps(existing, indent=2), encoding="utf-8")

    valid_html = (
        '<span id="acrPopover" title="4.9 out of 5 stars"></span>'
        '<span id="acrCustomerReviewText">250 ratings</span>'
    )

    def fake_fetch(url, **kwargs):
        if url.endswith("/a"):
            return valid_html
        return "<html>api-services-support@amazon.com</html>"

    monkeypatch.setattr(update_amazon_stats, "fetch_text", fake_fetch)

    update_amazon_stats.main(books_dir=books_dir, output_file=output_file, delay=0)

    after = json.loads(output_file.read_text(encoding="utf-8"))
    assert after["date_retrieval"] != "2025-12-01"
    assert after["books"]["book_a"]["rating"] == 4.9
    assert after["books"]["book_a"]["ratings_count"] == 250
    assert after["books"]["book_b"] == existing["books"]["book_b"]


# ---------------------------------------------------------------------------
# Workflow & Container hardening invariants
# ---------------------------------------------------------------------------

def test_update_workflows_have_concurrency_integrity_gate_and_rebase():
    workflow_dir = REPO_ROOT / ".github" / "workflows"
    update_workflows = sorted(workflow_dir.glob("update_*.yml"))
    assert len(update_workflows) >= 7

    for wf in update_workflows:
        text = wf.read_text(encoding="utf-8")
        assert "group: data-sync" in text, f"{wf.name} missing concurrency group: data-sync"
        assert "cancel-in-progress: false" in text, f"{wf.name} missing cancel-in-progress: false"
        assert "uv run pytest tests/test_data_integrity.py" in text, (
            f"{wf.name} missing data integrity test gate"
        )
        assert "git pull --rebase" in text, f"{wf.name} missing git pull --rebase"

    stats_wf = (workflow_dir / "update_stats.yml").read_text(encoding="utf-8")
    assert "data/code/r" not in stats_wf, "update_stats.yml must not stage unrelated data/code/r files"


def test_container_hardening_invariants():
    dockerfile = (REPO_ROOT / "Dockerfile").read_text(encoding="utf-8")
    copy_lock_idx = dockerfile.index("COPY pyproject.toml uv.lock")
    uv_sync_idx = dockerfile.index("uv sync --frozen --no-dev")
    copy_all_idx = dockerfile.index("COPY --chown=app:app . ./")
    assert copy_lock_idx < uv_sync_idx < copy_all_idx
    assert "\nUSER app\n" in dockerfile

    dockerignore_lines = {
        line.strip()
        for line in (REPO_ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert "scripts/" in dockerignore_lines
    assert "data/publications-review/" in dockerignore_lines
