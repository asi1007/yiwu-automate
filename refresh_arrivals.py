from __future__ import annotations

import argparse
import fcntl
import json
import logging
import sys
import tomllib
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIRECTORY = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIRECTORY.parents[1] / "shared/yiwu-arrivals/src"))

from yiwu_arrivals import ArrivalSnapshot, ChromeArrivalCollector


def configure_logging() -> None:
    from yiwu_scraper import JsonFormatter

    metadata = PROJECT_DIRECTORY.parents[1] / "shared/yiwu-arrivals/pyproject.toml"
    version = tomllib.loads(metadata.read_text())["project"]["version"]

    class ArrivalFormatter(JsonFormatter):
        def format(self, record: logging.LogRecord) -> str:
            entry = json.loads(super().format(record))
            entry["version"] = version
            return json.dumps(entry, ensure_ascii=False)

    for handler in logging.getLogger().handlers:
        handler.setFormatter(ArrivalFormatter())


def refresh(report_output: Path | None) -> int:
    load_dotenv(PROJECT_DIRECTORY / ".env")
    from google_sheet import GSheet
    from yiwu_scraper import _report_overdue_orders

    configure_logging()
    logging.getLogger(__name__).info("Chrome拡張機能で到着判定を開始します")
    report = ChromeArrivalCollector(PROJECT_DIRECTORY).collect()
    snapshot = ArrivalSnapshot.from_report(report)
    sheet = GSheet()
    pending = sheet.get_unshipped_rows()
    dates = snapshot.arrival_dates(datetime.now())
    matches = sheet._match_orders(pending, dates)
    updated = sheet.update_arrival_dates(pending, dates)
    values = sheet.ws.get_all_values()
    columns = sheet._find_header_columns(values[3])
    for match in matches:
        actual = values[match["sheet_row"] - 1][columns["到着日"]]
        if actual != match["arrival_date"]:
            raise RuntimeError(f"到着日の更新を確認できません: 行{match['sheet_row']}")
    sheet._all_data = values
    _report_overdue_orders(sheet)
    if report_output:
        report_output.write_text(json.dumps(report, ensure_ascii=False))
    logging.getLogger(__name__).info("到着確認完了: 注文%d件、更新%d行、実行日補完%s",
                                    len(snapshot.orders), updated, snapshot.detection_date_orders)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report-output", type=Path)
    args = parser.parse_args()
    lock_path = Path.home() / "Library/Caches/yiwu-arrivals/refresh.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("到着判定が別の処理で実行中です。完了後に再実行してください") from None
        return refresh(args.report_output)


if __name__ == "__main__":
    raise SystemExit(main())
