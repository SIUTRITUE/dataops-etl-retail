"""Gọi dataops-cli (file của Platform, nằm ở ops/dataops/dataops-cli.py).

Pipeline KHÔNG gửi dữ liệu lên Platform. Nó chỉ gửi:
  - trạng thái lượt chạy (RUNNING / SUCCESS / FAILED)
  - profile thống kê của lô (tính từ file CSV theo ops/dataops/batch.json)
  - vài trăm dòng log cuối khi lỗi
"""

import os
import subprocess
import sys

from etl import settings

GATE_HELD = 3  # mã thoát của `report --gate` khi model cho rằng lô bất thường


def load_env_file() -> None:
    """Đọc file .env (nếu có) khi chạy trên máy cá nhân. Trên CI thì biến đã có sẵn."""
    env_file = settings.ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def cli(*args: str) -> int:
    """Chạy một lệnh dataops-cli, trả về mã thoát."""
    command = [sys.executable, str(settings.DATAOPS_CLI), *args]
    result = subprocess.run(
        command, cwd=settings.ROOT, check=False, capture_output=True, text=True, encoding="utf-8",
        errors="replace",
    )
    print((result.stdout + result.stderr).rstrip())  # in ra để có trong pipeline.log
    return result.returncode
