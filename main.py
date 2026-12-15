
"""Run PySentinel system and website monitoring checks."""
import argparse
import csv
import json
import os
from datetime import datetime
from pathlib import Path

from checks import DiskSpaceCheck, FolderSizeCheck, LargeFileCheck, WebsiteCheck
from config import load_config

BASE_DIR = Path(__file__).resolve().parent
HISTORY_FILE = BASE_DIR / "history.json"
UPTIME_FILE = BASE_DIR / "uptime.csv"

UPTIME_FIELDS = [
    "timestamp", "url", "status_code",
    "response_ms", "status", "detail"
]

COLORS = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m"
}
RESET = "\033[0m"


def build_checks(config):
    checks = [
        DiskSpaceCheck(
            config["disk_path"],
            config["min_free_percent"],
            config.get("fail_free_percent", 5)
        )
    ]

    for folder in config["folders_to_watch"]:
        checks.append(
            FolderSizeCheck(
                folder,
                config["max_folder_mb"],
                config.get("fail_folder_mb")
            )
        )

        checks.append(
            LargeFileCheck(
                folder,
                config["max_file_mb"],
                config.get("fail_file_mb")
            )
        )

    for site in config.get("sites", []):
        if isinstance(site, str):
            url, expected_word = site, None
        else:
            url = site.get("url", "")
            expected_word = site.get("expected_word")

        if not url:
            raise ValueError("Each website entry must contain a URL.")

        checks.append(
            WebsiteCheck(
                url,
                config.get("website_timeout_seconds", 5),
                config.get("slow_response_ms", 2000),
                expected_word
            )
        )

    return checks


def load_history():
    if not HISTORY_FILE.exists():
        return []

    try:
        with HISTORY_FILE.open("r", encoding="utf-8") as history_file:
            data = json.load(history_file)

        return data if isinstance(data, list) else []

    except (json.JSONDecodeError, OSError):
        return []


def save_history(run_record):
    history = (load_history() + [run_record])[-50:]

    with HISTORY_FILE.open("w", encoding="utf-8") as history_file:
        json.dump(history, history_file, indent=2)


def append_uptime(results, timestamp):
    websites = [
        result for result in results
        if "url" in result
    ]

    if not websites:
        return

    needs_header = (
        not UPTIME_FILE.exists()
        or UPTIME_FILE.stat().st_size == 0
    )

    with UPTIME_FILE.open(
        "a", newline="", encoding="utf-8"
    ) as csv_file:

        writer = csv.DictWriter(
            csv_file,
            fieldnames=UPTIME_FIELDS
        )

        if needs_header:
            writer.writeheader()

        for item in websites:
            writer.writerow({
                "timestamp": timestamp,
                **{
                    key: item.get(key, "")
                    for key in UPTIME_FIELDS
                    if key != "timestamp"
                }
            })


def print_uptime_report():
    if not UPTIME_FILE.exists():
        print("No uptime data yet. Run PySentinel first.")
        return

    stats = {}

    try:
        with UPTIME_FILE.open(
            "r", newline="", encoding="utf-8"
        ) as csv_file:

            for row in csv.DictReader(csv_file):
                url = row.get("url", "")

                if not url:
                    continue

                site = stats.setdefault(
                    url,
                    {"total": 0, "up": 0, "times": []}
                )

                site["total"] += 1

                try:
                    code = int(row.get("status_code") or 0)
                except ValueError:
                    code = 0

                # A slow 2xx response is still uptime.
                if 200 <= code < 300:
                    site["up"] += 1

                try:
                    if row.get("response_ms"):
                        site["times"].append(
                            float(row["response_ms"])
                        )
                except ValueError:
                    pass

    except OSError as error:
        print(f"Could not read uptime history: {error}")
        return

    if not stats:
        print("No website records found in uptime.csv.")
        return

    print("\n============== WEBSITE UPTIME REPORT ==============")

    print(
        f"{'Website':55} {'Uptime':>9} "
        f"{'Avg response':>15} {'Checks':>8}"
    )

    print("-" * 91)

    for url, site in sorted(stats.items()):
        uptime = site["up"] / site["total"] * 100

        average = (
            f"{sum(site['times']) / len(site['times']):.2f} ms"
            if site["times"]
            else "N/A"
        )

        print(
            f"{url[:55]:55} {uptime:8.2f}% "
            f"{average:>15} {site['total']:8}"
        )


def print_summary():
    history = load_history()

    if not history:
        print("No monitoring history yet. Run PySentinel first.")
        return

    failure_counts = {}

    for run_record in history:
        for result in run_record.get("results", []):

            if result.get("status") == "FAIL":
                name = result.get("name", "Unknown check")

                failure_counts[name] = (
                    failure_counts.get(name, 0) + 1
                )

    print("\n========== FAILURE SUMMARY ==========")
    print(f"Runs stored: {len(history)}")

    if not failure_counts:
        print("No failures recorded.")
    else:
        for name, count in sorted(failure_counts.items()):
            print(f"{name}: {count} failure(s)")


def main():
    parser = argparse.ArgumentParser(
        description="PySentinel system and website monitor"
    )

    parser.add_argument(
        "--summary",
        action="store_true",
        help="Show saved failure counts and exit"
    )

    parser.add_argument(
        "--report",
        action="store_true",
        help="Show website uptime and response-time report"
    )

    args = parser.parse_args()

    os.system("")

    if args.summary:
        print_summary()
        return

    if args.report:
        print_uptime_report()
        return

    try:
        config = load_config()
        checks = build_checks(config)

    except (
        OSError,
        json.JSONDecodeError,
        ValueError
    ) as error:

        raise SystemExit(f"Configuration error: {error}")

    print("=" * 55)
    print("PYSENTINEL - COMPUTER & WEBSITE MONITOR")
    print("=" * 55)

    results = []

    for check in checks:
        result = check.run()
        results.append(result)

        color = COLORS.get(result["status"], "")

        print(
            f"{color}[{result['status']}]{RESET} "
            f"{result['name']}: {result['detail']}"
        )

    timestamp = datetime.now().isoformat(timespec="seconds")

    try:
        save_history({
            "timestamp": timestamp,
            "results": results
        })

        print(
            f"\nRun saved to {HISTORY_FILE.name} "
            "(last 50 runs retained)."
        )

    except OSError as error:
        print(f"\nCould not save history: {error}")

    try:
        append_uptime(results, timestamp)

        if any("url" in item for item in results):
            print(
                f"Website results appended to {UPTIME_FILE.name}."
            )

    except OSError as error:
        print(f"Could not save website history: {error}")


if __name__ == "__main__":
    main()
