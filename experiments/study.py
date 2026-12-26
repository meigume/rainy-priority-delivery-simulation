import csv
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    payload = subprocess.check_output(["node", "experiments/study.js"], cwd=ROOT)
    tables = json.loads(payload)
    directory = ROOT / "results"
    directory.mkdir(exist_ok=True)
    for name, expected in (("personal", 330), ("policies", 180), ("stress", 930),
                           ("sensitivity", 360)):
        rows = tables[name]
        if len(rows) != expected:
            raise ValueError(f"{name} 行数错误")
        with (directory / f"{name}.csv").open("w", newline="", encoding="utf-8") as fp:
            writer = csv.DictWriter(fp, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        print(f"{name}.csv  {len(rows)}")


if __name__ == "__main__":
    main()
