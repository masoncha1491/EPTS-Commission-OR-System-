#!/usr/bin/env python3
from pathlib import Path
import shutil


ROOT = Path(__file__).resolve().parent
UPLOAD_DIR = ROOT.parent / ".uploads"
SOURCE_ROOT = ROOT / "source_documents"
MASTER_SOURCE_DIR = SOURCE_ROOT / "master_lists"
AGENT_SOURCE_DIR = SOURCE_ROOT / "agent_statements"


def guess_target_folder(pdf_path: Path) -> Path:
    if "_723100_" in pdf_path.name:
        return MASTER_SOURCE_DIR
    return AGENT_SOURCE_DIR


def main() -> int:
    MASTER_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    AGENT_SOURCE_DIR.mkdir(parents=True, exist_ok=True)

    if not UPLOAD_DIR.exists():
        print("No .uploads folder found. Nothing to bootstrap.")
        return 0

    copied = 0
    for pdf_path in sorted(UPLOAD_DIR.glob("*.pdf")):
        target_folder = guess_target_folder(pdf_path)
        target_path = target_folder / pdf_path.name
        if target_path.exists():
            continue
        shutil.copy2(pdf_path, target_path)
        copied += 1

    print(f"Bootstrapped {copied} PDF file(s) into source_documents.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
