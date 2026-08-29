#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def run_step(script_name: str) -> None:
    script_path = ROOT / script_name
    result = subprocess.run([sys.executable, str(script_path)], text=True)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main() -> int:
    run_step("bootstrap_source_documents.py")
    run_step("run_epts_commission_system.py")
    run_step("build_html_portal.py")
    print("EPTS HTML system refreshed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
