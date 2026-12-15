"""Chạy liên tiếp N lô sạch (các ngày kế tiếp) để Platform gom profile, đủ dữ liệu train model.

    uv run python -m etl.backfill --count 40
"""

import argparse
import subprocess
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=40)
    count = parser.parse_args().count
    failed = 0
    for index in range(1, count + 1):
        print(f"=== backfill {index}/{count}")
        code = subprocess.run([sys.executable, "-m", "etl.pipeline"], check=False).returncode
        failed += code != 0
    print(f"backfill: {count - failed}/{count} lô thành công, {failed} lô bị giữ")


if __name__ == "__main__":
    main()
