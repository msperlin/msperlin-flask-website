"""Shared HTTP fetching (with timeout & retries) and atomic JSON writing helpers."""

import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_TIMEOUT = 15
DEFAULT_RETRIES = 3
DEFAULT_BACKOFF = 1.0
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; msperlin-website-updater/1.0)"

# HTTP status codes that are transient and worth retrying.
_RETRYABLE_STATUS_CODES = frozenset({408, 429, 500, 502, 503, 504})


def fetch_text(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
    encoding: str = "utf-8",
    errors: str = "strict",
) -> str:
    """Fetch a URL as decoded text with a timeout and exponential-backoff retries."""
    if retries < 1:
        raise ValueError("retries must be >= 1")

    req_headers = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        req_headers.update(headers)

    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, headers=req_headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return response.read().decode(encoding, errors=errors)
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code not in _RETRYABLE_STATUS_CODES or attempt == retries:
                raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt == retries:
                raise

        if backoff > 0:
            time.sleep(backoff * (2 ** (attempt - 1)))

    assert last_exc is not None
    raise last_exc


def fetch_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    retries: int = DEFAULT_RETRIES,
    backoff: float = DEFAULT_BACKOFF,
):
    """Fetch a URL and parse its body as JSON."""
    text = fetch_text(
        url,
        headers=headers,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    return json.loads(text)


def atomic_write_json(
    path: str | os.PathLike[str],
    data,
    *,
    indent: int = 4,
    trailing_newline: bool = True,
    ensure_ascii: bool = True,
) -> None:
    """Atomically write JSON data to `path` via a sibling temp file + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = tmp.name
            json.dump(data, tmp, indent=indent, ensure_ascii=ensure_ascii)
            if trailing_newline:
                tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, target)
    except BaseException:
        if tmp_path is not None and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise
