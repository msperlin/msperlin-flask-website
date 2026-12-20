"""Fetch author-level metrics and per-paper citations/OA links from OpenAlex.

Uses the public OpenAlex API (no API key or scraping required, polite pool via
the email in data/about.json) to:
  1. Write author metrics + citations-by-year history to data/stats/openalex.json
  2. Refresh per-paper OpenAlex citations, open_access_url, openalex_id, and
     topics across data/publications/*.json by matching on OpenAlex ID, DOI, or
     normalized title.
"""

import datetime
import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ABOUT_PATH = ROOT / "data" / "about.json"
STATS_PATH = ROOT / "data" / "stats" / "openalex.json"
PUBS_DIR = ROOT / "data" / "publications"

OPENALEX_BASE = "https://api.openalex.org"
TIMEOUT = 30


def load_json(path: Path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data, indent: int = 2):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=indent, ensure_ascii=False)
        f.write("\n")


def fetch_json(url: str, user_agent: str):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_doi(raw: str) -> str:
    if not raw:
        return ""
    text = raw.strip()
    m = re.search(r"10\.\d{4,9}/[^\s\"<>]+", text, re.IGNORECASE)
    return m.group(0).rstrip(".,;)").lower() if m else ""


def normalize_title(title: str) -> str:
    if not title:
        return ""
    decomposed = unicodedata.normalize("NFKD", title)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", stripped.lower()).strip()


def short_openalex_id(raw_id: str) -> str:
    if not raw_id:
        return ""
    return raw_id.rstrip("/").rsplit("/", 1)[-1]


def fetch_author(orcid: str, user_agent: str) -> dict:
    url = f"{OPENALEX_BASE}/authors/https://orcid.org/{urllib.parse.quote(orcid)}"
    return fetch_json(url, user_agent)


def fetch_author_works(author_id: str, user_agent: str) -> list[dict]:
    """Fetch all works for the author using cursor pagination."""
    works = []
    cursor = "*"
    while cursor:
        params = urllib.parse.urlencode({
            "filter": f"author.id:{author_id}",
            "per-page": "200",
            "cursor": cursor,
            "select": "id,doi,title,publication_year,cited_by_count,open_access,topics",
        })
        url = f"{OPENALEX_BASE}/works?{params}"
        payload = fetch_json(url, user_agent)
        batch = payload.get("results") or []
        works.extend(batch)
        next_cursor = (payload.get("meta") or {}).get("next_cursor")
        if not batch or not next_cursor or next_cursor == cursor:
            break
        cursor = next_cursor
    return works


def fetch_work_by_doi(doi: str, user_agent: str):
    url = (
        f"{OPENALEX_BASE}/works/doi:{urllib.parse.quote(doi, safe='/')}"
        "?select=id,doi,title,publication_year,cited_by_count,open_access,topics"
    )
    try:
        return fetch_json(url, user_agent)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise


def build_author_stats(author: dict) -> dict:
    summary = author.get("summary_stats") or {}
    raw_counts = sorted(
        (author.get("counts_by_year") or []),
        key=lambda row: int(row.get("year") or 0),
    )

    # Keep citations per year starting from the first year with non-zero citations
    # so the chart doesn't have a long flat zero tail.
    cites_per_year = {}
    started = False
    for row in raw_counts:
        year = row.get("year")
        cites = int(row.get("cited_by_count") or 0)
        if year is None:
            continue
        if cites > 0:
            started = True
        if started:
            cites_per_year[str(year)] = cites

    oa_id = short_openalex_id(author.get("id") or "")
    return {
        "openalex_id": oa_id,
        "openalex_url": f"https://openalex.org/{oa_id}" if oa_id else "",
        "orcid": author.get("orcid") or "",
        "display_name": author.get("display_name") or "",
        "works_count": int(author.get("works_count") or 0),
        "cited_by_count": int(author.get("cited_by_count") or 0),
        "h_index": int(summary.get("h_index") or 0),
        "i10_index": int(summary.get("i10_index") or 0),
        "two_yr_mean_citedness": round(float(summary.get("2yr_mean_citedness") or 0.0), 2),
        "cites_per_year": cites_per_year,
        "counts_by_year": raw_counts,
        "date_retrieval": datetime.date.today().isoformat(),
    }


def extract_work_fields(work: dict) -> dict:
    fields = {}
    oa_id = short_openalex_id(work.get("id") or "")
    if oa_id:
        fields["openalex_id"] = oa_id
    if work.get("cited_by_count") is not None:
        fields["cited_by_count_openalex"] = int(work["cited_by_count"])

    open_access = work.get("open_access") or {}
    if open_access.get("is_oa") is not None:
        fields["open_access"] = bool(open_access["is_oa"])
    if open_access.get("oa_url"):
        fields["open_access_url"] = open_access["oa_url"]

    topics = [
        t.get("display_name")
        for t in (work.get("topics") or [])[:4]
        if t.get("display_name")
    ]
    if topics:
        fields["topics"] = topics

    return fields


def update_publications(works: list[dict], user_agent: str) -> tuple[int, int]:
    by_id = {}
    by_doi = {}
    by_title = {}

    for work in works:
        oa_id = short_openalex_id(work.get("id") or "")
        if oa_id:
            by_id[oa_id] = work
        doi = normalize_doi(work.get("doi") or "")
        if doi:
            by_doi[doi] = work
        norm_title = normalize_title(work.get("title") or "")
        if norm_title:
            # Prefer the work with higher cited_by_count if duplicates exist
            existing = by_title.get(norm_title)
            if not existing or int(work.get("cited_by_count") or 0) > int(existing.get("cited_by_count") or 0):
                by_title[norm_title] = work

    matched = 0
    changed = 0

    for pub_path in sorted(PUBS_DIR.glob("*.json")):
        entry = load_json(pub_path)
        pub_oa_id = short_openalex_id(entry.get("openalex_id") or "")
        pub_doi = normalize_doi(entry.get("doi") or entry.get("link") or "")
        pub_title = normalize_title(entry.get("title") or "")

        work = None
        if pub_oa_id and pub_oa_id in by_id:
            work = by_id[pub_oa_id]
        elif pub_doi and pub_doi in by_doi:
            work = by_doi[pub_doi]
        elif pub_title and pub_title in by_title:
            candidate = by_title[pub_title]
            try:
                pub_year = int(entry.get("year") or 0)
                cand_year = int(candidate.get("publication_year") or 0)
            except (TypeError, ValueError):
                pub_year, cand_year = 0, 0
            if not pub_year or not cand_year or abs(pub_year - cand_year) <= 2:
                work = candidate
        elif pub_doi:
            # Fallback: direct DOI lookup in OpenAlex in case the work isn't
            # linked to the author profile yet.
            work = fetch_work_by_doi(pub_doi, user_agent)

        if not work:
            continue

        matched += 1
        fields = extract_work_fields(work)
        updated = False

        for key in ("openalex_id", "cited_by_count_openalex", "open_access"):
            if key in fields and entry.get(key) != fields[key]:
                entry[key] = fields[key]
                updated = True

        # Only fill or update open_access_url when OpenAlex provides one
        if fields.get("open_access_url") and entry.get("open_access_url") != fields["open_access_url"]:
            entry["open_access_url"] = fields["open_access_url"]
            updated = True

        # Populate topics if not already set
        if fields.get("topics") and not entry.get("topics"):
            entry["topics"] = fields["topics"]
            updated = True

        if updated:
            save_json(pub_path, entry, indent=4)
            changed += 1

    return matched, changed


def main() -> int:
    about = load_json(ABOUT_PATH)
    orcid = (about.get("orcid") or "").strip()
    email = (about.get("email") or "").strip()
    if not orcid:
        print("Error: 'orcid' missing in data/about.json", file=sys.stderr)
        return 1

    user_agent = f"msperlin.com (mailto:{email})" if email else "msperlin.com"

    print(f"Fetching OpenAlex author profile for ORCID {orcid}...")
    author = fetch_author(orcid, user_agent)
    stats = build_author_stats(author)
    save_json(STATS_PATH, stats)
    print(
        f"Saved {STATS_PATH}: {stats['cited_by_count']} citations, "
        f"h-index {stats['h_index']}, i10-index {stats['i10_index']}, "
        f"{len(stats['cites_per_year'])} years of citation history."
    )

    author_id = stats["openalex_id"]
    if author_id:
        print(f"Fetching OpenAlex works for author {author_id}...")
        works = fetch_author_works(author_id, user_agent)
        print(f"Retrieved {len(works)} works from OpenAlex.")
        matched, changed = update_publications(works, user_agent)
        print(f"Matched {matched} local publications; updated {changed} files.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
