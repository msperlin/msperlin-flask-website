import datetime
import glob
import json
import os

try:
    from scripts._http import DEFAULT_TIMEOUT, atomic_write_json, fetch_json
except ImportError:
    from _http import DEFAULT_TIMEOUT, atomic_write_json, fetch_json

MAX_HISTORY = 24


def update_history(pkg_data, downloads_last_month, total_downloads):
    """Append/replace this month's snapshot so the site can chart a trend."""
    stamp = datetime.date.today().strftime("%Y-%m")
    history = [entry for entry in (pkg_data.get("history") or [])
               if entry.get("date") != stamp]
    history.append({
        "date": stamp,
        "downloads_last_month": int(downloads_last_month or 0),
        "total_downloads": int(total_downloads or 0),
    })
    history.sort(key=lambda entry: entry["date"])
    pkg_data["history"] = history[-MAX_HISTORY:]


def fetch_cran_downloads(package_name, start_date, end_date):
    url = f"https://cranlogs.r-pkg.org/downloads/total/{start_date}:{end_date}/{package_name}"
    try:
        data = fetch_json(url, timeout=DEFAULT_TIMEOUT)
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            downloads = data[0].get("downloads")
            if downloads is not None:
                return int(downloads)
    except Exception as e:
        print(f"Error fetching cranlogs for {package_name} from {start_date} to {end_date}: {e}")
    return None


def fetch_cran_downloads_last_month(package_name):
    url = f"https://cranlogs.r-pkg.org/downloads/total/last-month/{package_name}"
    try:
        data = fetch_json(url, timeout=DEFAULT_TIMEOUT)
        if isinstance(data, list) and len(data) > 0 and isinstance(data[0], dict):
            downloads = data[0].get("downloads")
            if downloads is not None:
                return int(downloads)
    except Exception as e:
        print(f"Error fetching cranlogs last-month for {package_name}: {e}")
    return None


def main(target_dir=None):
    if target_dir is None:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        target_dir = os.path.join(project_root, "data", "code", "r")

    # CRAN logs started around 2012-10-01
    start_date = "2012-10-01"
    end_date = datetime.date.today().isoformat()

    for filepath in sorted(glob.glob(os.path.join(target_dir, "*.json"))):
        with open(filepath, "r", encoding="utf-8") as f:
            pkg_data = json.load(f)

        pkg_name = pkg_data.get("title", "")
        if not pkg_name or not pkg_data.get("date_of_submission"):
            continue

        downloads_last_month = fetch_cran_downloads_last_month(pkg_name)
        total_downloads = fetch_cran_downloads(pkg_name, start_date, end_date)

        if downloads_last_month is None or total_downloads is None:
            print(f"Skipping {pkg_name}: failed to fetch CRAN download counts.")
            continue

        # update fields
        pkg_data["number_of_downloads"] = downloads_last_month
        pkg_data["downloads_last_month"] = downloads_last_month
        pkg_data["total_downloads"] = total_downloads
        pkg_data["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        update_history(pkg_data, downloads_last_month, total_downloads)

        atomic_write_json(filepath, pkg_data, indent=4)
        print(f"Updated {pkg_name} with {downloads_last_month} downloads last month and {total_downloads} total downloads.")


if __name__ == '__main__':
    main()
