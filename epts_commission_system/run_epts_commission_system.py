#!/usr/bin/env python3
import csv
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
UPLOAD_DIR = ROOT.parent / ".uploads"
OUTPUT_DIR = ROOT / "output"
SOURCE_ROOT = ROOT / "source_documents"
MASTER_SOURCE_DIR = SOURCE_ROOT / "master_lists"
AGENT_SOURCE_DIR = SOURCE_ROOT / "agent_statements"


AMOUNT_RE = r"\(?[\d,]+\.\d{2}\)?"


def normalize_spaces(text: str) -> str:
    return " ".join(text.replace("\x0c", " ").split())


def normalize_name(text: str) -> str:
    cleaned = normalize_spaces(text).upper()
    cleaned = re.sub(r"[^A-Z0-9 ]+", " ", cleaned)
    return " ".join(cleaned.split())


def parse_amount(value: str) -> float:
    value = value.strip()
    negative = value.startswith("(") and value.endswith(")")
    cleaned = value.replace(",", "").replace("(", "").replace(")", "")
    number = float(cleaned)
    return -number if negative else number


def format_amount(value: float) -> str:
    return f"{value:.2f}"


def parse_month_from_date(date_text: str) -> str:
    if len(date_text) >= 6 and date_text[:6].isdigit():
        return f"{date_text[:4]}-{date_text[4:6]}"
    return ""


def parse_filename_meta(pdf_path: Path) -> dict:
    name = pdf_path.stem
    code_match = re.search(r"_(\d{6})_", name)
    date_match = re.search(r"_(\d{8})", name)
    label_match = re.search(r"_(\d{6})_(.+?)_(\d{8})", name)
    return {
        "source_file": pdf_path.name,
        "source_path": str(pdf_path),
        "source_bucket": pdf_path.parent.name,
        "agent_code_hint": code_match.group(1) if code_match else "",
        "agent_label_hint": normalize_spaces(label_match.group(2)) if label_match else "",
        "statement_date": date_match.group(1) if date_match else "",
        "statement_month": parse_month_from_date(date_match.group(1)) if date_match else "",
    }


def collect_pdf_files() -> list[Path]:
    source_paths = []
    for folder in [MASTER_SOURCE_DIR, AGENT_SOURCE_DIR]:
        if folder.exists():
            source_paths.extend(sorted(folder.glob("*.pdf")))
    if source_paths:
        return sorted(source_paths)
    if UPLOAD_DIR.exists():
        return sorted(UPLOAD_DIR.glob("*.pdf"))
    return []


def extract_pdf_text(pdf_path: Path) -> str:
    with tempfile.TemporaryDirectory() as tmp_dir:
        txt_path = Path(tmp_dir) / f"{pdf_path.stem}.txt"
        command = ["pdftotext", "-layout", str(pdf_path), str(txt_path)]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"pdftotext failed for {pdf_path.name}: {result.stderr.strip()}")
        return txt_path.read_text(encoding="utf-8", errors="ignore")


def infer_agent_header(text: str, meta: dict) -> tuple[str, str]:
    pattern = re.compile(
        r"AGENT'S STATEMENT OF ACCOUNT FOR THE MONTH OF .*?\n([^\n]+?)\s+BRANCH\s*:.*?AGENT CODE:\s*(\d{6})",
        re.S,
    )
    match = pattern.search(text)
    if match:
        return normalize_spaces(match.group(1)), match.group(2)
    return meta.get("agent_label_hint", ""), meta.get("agent_code_hint", "")


def detect_document_type(text: str) -> str:
    if "OVERRIDING COMMISSION DETAILS" in text:
        return "master"
    if "AGENT'S STATEMENT OF ACCOUNT" in text:
        return "agent_statement"
    return "unknown"


def parse_agent_statement(text: str, meta: dict) -> tuple[list[dict], list[dict]]:
    agent_name, agent_code = infer_agent_header(text, meta)
    details = []
    summaries = []

    detail_pattern = re.compile(
        rf"(?<!\d)(\d{{8}})\s+.*?(Comm_([A-Z]+)):(.+?)\s+({AMOUNT_RE})\s+({AMOUNT_RE})\s*$"
    )
    summary_pattern = re.compile(
        rf"(OR Comm_[A-Z]+ - \d+(?:st|nd|rd|th) year|BSC Basic Comm(?: - Upside)?|BSC OR Comm(?: - Upside)?)\s+({AMOUNT_RE})\s+({AMOUNT_RE})\s*$"
    )

    normalized_agent_name = normalize_name(agent_name)
    for raw_line in text.splitlines():
        line = raw_line.replace("\x0c", " ").rstrip()
        if "Comm_" in line:
            match = detail_pattern.search(line)
            if not match:
                continue
            policy_no = match.group(1)
            commission_code = match.group(2)
            product_type = match.group(3)
            customer_name = normalize_spaces(match.group(4))
            debit = parse_amount(match.group(5))
            credit = parse_amount(match.group(6))
            details.append(
                {
                    "statement_month": meta["statement_month"],
                    "statement_date": meta["statement_date"],
                    "source_file": meta["source_file"],
                    "agent_code": agent_code,
                    "agent_name": agent_name,
                    "policy_no": policy_no,
                    "product_type": product_type,
                    "commission_code": commission_code,
                    "customer_name": customer_name,
                    "debit": format_amount(debit),
                    "credit": format_amount(credit),
                    "is_self_case": "Y" if normalize_name(customer_name) == normalized_agent_name else "N",
                }
            )
            continue

        if "OR Comm_" in line or "BSC " in line:
            match = summary_pattern.search(line)
            if not match:
                continue
            item_name = normalize_spaces(match.group(1))
            debit = parse_amount(match.group(2))
            credit = parse_amount(match.group(3))
            year_match = re.search(r"(\d+)(?:st|nd|rd|th) year", item_name)
            summaries.append(
                {
                    "statement_month": meta["statement_month"],
                    "statement_date": meta["statement_date"],
                    "source_file": meta["source_file"],
                    "agent_code": agent_code,
                    "agent_name": agent_name,
                    "summary_item": item_name,
                    "product_type": re.search(r"OR Comm_([A-Z]+)", item_name).group(1) if "OR Comm_" in item_name else "",
                    "premium_year": year_match.group(1) if year_match else "",
                    "debit": format_amount(debit),
                    "credit": format_amount(credit),
                }
            )

    return details, summaries


def parse_master_personal_line(line: str) -> dict | None:
    match = re.match(rf"^(\d{{8}})\(([A-Z]+)\)\s+(\d+)\s+({AMOUNT_RE})\s+({AMOUNT_RE})\s*$", line)
    if not match:
        return None
    return {
        "policy_no": match.group(1),
        "product_type": match.group(2),
        "premium_year": int(match.group(3)),
        "premium": parse_amount(match.group(4)),
        "gross_amount": parse_amount(match.group(5)),
        "net_amount": parse_amount(match.group(5)),
        "allocated_agent_code": "723100",
        "allocated_agent_rank": "AM",
        "related_agent_code": "",
        "related_agent_rank": "",
        "relationship_code": "",
    }


def parse_master_network_line(line: str, section: str) -> dict | None:
    base_match = re.match(
        rf"^(\d{{6}})\s+\(([A-Z]+)\)\s+(\d{{8}})\(([A-Z]+)\)\s+(\d+)\s+({AMOUNT_RE})\s+(.*)$",
        line,
    )
    if not base_match:
        return None

    agent_code = base_match.group(1)
    agent_rank = base_match.group(2)
    policy_no = base_match.group(3)
    product_type = base_match.group(4)
    premium_year = int(base_match.group(5))
    premium = parse_amount(base_match.group(6))
    tail = base_match.group(7).strip()
    amounts = re.findall(AMOUNT_RE, tail)
    if len(amounts) < 2:
        return None

    related_code_match = re.search(r"(\d{6})\s+\(([A-Z]+)\)", tail)
    related_agent_code = related_code_match.group(1) if related_code_match else ""
    related_agent_rank = related_code_match.group(2) if related_code_match else ""
    gross_amount = parse_amount(amounts[0])
    relationship_amount = parse_amount(amounts[-2])
    net_amount = parse_amount(amounts[-1])

    return {
        "policy_no": policy_no,
        "product_type": product_type,
        "premium_year": premium_year,
        "premium": premium,
        "gross_amount": gross_amount,
        "net_amount": net_amount,
        "allocated_agent_code": agent_code,
        "allocated_agent_rank": agent_rank,
        "related_agent_code": related_agent_code,
        "related_agent_rank": related_agent_rank,
        "relationship_code": "AGA" if section == "direct_or" else "UM_PARALLEL",
        "relationship_amount": relationship_amount,
    }


def parse_master_statement(text: str, meta: dict) -> list[dict]:
    records = []
    section = None

    for raw_line in text.splitlines():
        line = raw_line.replace("\x0c", " ").strip()
        if not line:
            continue

        if line.startswith("Details of Personal Overriding Commission"):
            section = "personal_or"
            continue
        if line.startswith("Details of Direct Overriding Commission"):
            section = "direct_or"
            continue
        if line.startswith("Details of Indirect Overriding Commission"):
            section = "indirect_or"
            continue

        if not section:
            continue

        if (
            line.startswith("Agent Name")
            or line.startswith("Agent Code")
            or line.startswith("Immediate Superior")
            or line.startswith("Policy No.")
            or line.startswith("Cross Ref.")
            or line.startswith("Page ")
            or line.startswith("For The Month")
            or line.startswith("OVERRIDING COMMISSION DETAILS")
            or line.startswith("Total")
            or line.startswith("Year")
        ):
            continue

        if section == "personal_or":
            parsed = parse_master_personal_line(line)
        else:
            parsed = parse_master_network_line(line, section)

        if not parsed:
            continue

        records.append(
            {
                "statement_month": meta["statement_month"],
                "statement_date": meta["statement_date"],
                "source_file": meta["source_file"],
                "section": section,
                "policy_no": parsed["policy_no"],
                "product_type": parsed["product_type"],
                "premium_year": str(parsed["premium_year"]),
                "is_renewal": "Y" if parsed["premium_year"] > 1 else "N",
                "premium": format_amount(parsed["premium"]),
                "gross_amount": format_amount(parsed["gross_amount"]),
                "relationship_code": parsed.get("relationship_code", ""),
                "relationship_amount": format_amount(parsed.get("relationship_amount", 0.0))
                if "relationship_amount" in parsed
                else "",
                "net_amount": format_amount(parsed["net_amount"]),
                "allocated_agent_code": parsed["allocated_agent_code"],
                "allocated_agent_rank": parsed["allocated_agent_rank"],
                "related_agent_code": parsed["related_agent_code"],
                "related_agent_rank": parsed["related_agent_rank"],
            }
        )

    return records


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def build_customer_map(agent_details: list[dict]) -> tuple[dict, list[dict]]:
    grouped = defaultdict(list)
    for row in agent_details:
        grouped[(row["agent_code"], row["policy_no"])].append(row)

    mapping = {}
    unique_rows = []
    for (agent_code, policy_no), rows in sorted(grouped.items()):
        customer_counter = Counter(row["customer_name"] for row in rows if row["customer_name"])
        agent_name_counter = Counter(row["agent_name"] for row in rows if row["agent_name"])
        customer_name = customer_counter.most_common(1)[0][0] if customer_counter else ""
        agent_name = agent_name_counter.most_common(1)[0][0] if agent_name_counter else ""
        months = sorted({row["statement_month"] for row in rows if row["statement_month"]})
        source_files = sorted({row["source_file"] for row in rows})
        mapping[(agent_code, policy_no)] = {
            "agent_code": agent_code,
            "agent_name": agent_name,
            "policy_no": policy_no,
            "customer_name": customer_name,
            "source_count": len(rows),
            "first_month": months[0] if months else "",
            "last_month": months[-1] if months else "",
        }
        unique_rows.append(
            {
                "agent_code": agent_code,
                "agent_name": agent_name,
                "policy_no": policy_no,
                "customer_name": customer_name,
                "source_count": str(len(rows)),
                "first_month": months[0] if months else "",
                "last_month": months[-1] if months else "",
                "source_files": " | ".join(source_files),
            }
        )
    return mapping, unique_rows


def enrich_master_records(master_rows: list[dict], customer_map: dict) -> list[dict]:
    enriched = []
    for row in master_rows:
        map_key = (row["allocated_agent_code"], row["policy_no"])
        mapped = customer_map.get(map_key, {})
        bucket = "personal_or" if row["section"] == "personal_or" else ("renewal_or" if row["is_renewal"] == "Y" else "first_year_or")
        enriched.append(
            {
                **row,
                "matched_agent_name": mapped.get("agent_name", ""),
                "matched_customer_name": mapped.get("customer_name", ""),
                "bucket": bucket,
            }
        )
    return enriched


def build_monthly_rollup(agent_details: list[dict], master_rows: list[dict]) -> list[dict]:
    rollup = defaultdict(lambda: defaultdict(float))
    names = {}

    for row in agent_details:
        key = (row["statement_month"], row["agent_code"])
        rollup[key]["agent_statement_credit"] += float(row["credit"])
        rollup[key]["agent_statement_items"] += 1
        rollup[key]["self_case_credit"] += float(row["credit"]) if row["is_self_case"] == "Y" else 0.0
        names[key] = row["agent_name"]

    for row in master_rows:
        key = (row["statement_month"], row["allocated_agent_code"])
        amount = float(row["net_amount"])
        if row["section"] == "personal_or":
            rollup[key]["master_personal_or"] += amount
        elif row["section"] == "direct_or":
            rollup[key]["master_direct_or"] += amount
        elif row["section"] == "indirect_or":
            rollup[key]["master_indirect_or"] += amount
        rollup[key]["master_total_or"] += amount
        if key not in names:
            names[key] = row.get("matched_agent_name", "")

    output = []
    for key in sorted(rollup):
        month, agent_code = key
        data = rollup[key]
        output.append(
            {
                "statement_month": month,
                "agent_code": agent_code,
                "agent_name": names.get(key, ""),
                "agent_statement_items": str(int(data.get("agent_statement_items", 0))),
                "agent_statement_credit": format_amount(data.get("agent_statement_credit", 0.0)),
                "self_case_credit": format_amount(data.get("self_case_credit", 0.0)),
                "master_personal_or": format_amount(data.get("master_personal_or", 0.0)),
                "master_direct_or": format_amount(data.get("master_direct_or", 0.0)),
                "master_indirect_or": format_amount(data.get("master_indirect_or", 0.0)),
                "master_total_or": format_amount(data.get("master_total_or", 0.0)),
            }
        )
    return output


def main() -> int:
    pdf_files = collect_pdf_files()
    if not pdf_files:
        print("No PDF files found in source folders.", file=sys.stderr)
        return 1

    agent_details = []
    agent_summaries = []
    master_rows = []
    file_index = []

    for pdf_path in pdf_files:
        meta = parse_filename_meta(pdf_path)
        text = extract_pdf_text(pdf_path)
        document_type = detect_document_type(text)
        meta["document_type"] = document_type
        file_index.append(meta)

        if document_type == "agent_statement":
            details, summaries = parse_agent_statement(text, meta)
            agent_details.extend(details)
            agent_summaries.extend(summaries)
        elif document_type == "master":
            master_rows.extend(parse_master_statement(text, meta))

    customer_map, customer_rows = build_customer_map(agent_details)
    enriched_master_rows = enrich_master_records(master_rows, customer_map)
    personal_and_renewal_rows = [
        row for row in enriched_master_rows if row["section"] == "personal_or" or row["is_renewal"] == "Y"
    ]
    monthly_rollup = build_monthly_rollup(agent_details, enriched_master_rows)

    write_csv(
        OUTPUT_DIR / "file_index.csv",
        file_index,
        [
            "source_file",
            "source_bucket",
            "source_path",
            "document_type",
            "agent_code_hint",
            "agent_label_hint",
            "statement_date",
            "statement_month",
        ],
    )
    write_csv(
        OUTPUT_DIR / "agent_commission_details.csv",
        agent_details,
        [
            "statement_month",
            "statement_date",
            "source_file",
            "agent_code",
            "agent_name",
            "policy_no",
            "product_type",
            "commission_code",
            "customer_name",
            "debit",
            "credit",
            "is_self_case",
        ],
    )
    write_csv(
        OUTPUT_DIR / "agent_or_summary_lines.csv",
        agent_summaries,
        [
            "statement_month",
            "statement_date",
            "source_file",
            "agent_code",
            "agent_name",
            "summary_item",
            "product_type",
            "premium_year",
            "debit",
            "credit",
        ],
    )
    write_csv(
        OUTPUT_DIR / "customer_master_map.csv",
        customer_rows,
        ["agent_code", "agent_name", "policy_no", "customer_name", "source_count", "first_month", "last_month", "source_files"],
    )
    write_csv(
        OUTPUT_DIR / "epts_master_or_details.csv",
        enriched_master_rows,
        [
            "statement_month",
            "statement_date",
            "source_file",
            "section",
            "bucket",
            "policy_no",
            "product_type",
            "premium_year",
            "is_renewal",
            "premium",
            "gross_amount",
            "relationship_code",
            "relationship_amount",
            "net_amount",
            "allocated_agent_code",
            "allocated_agent_rank",
            "related_agent_code",
            "related_agent_rank",
            "matched_agent_name",
            "matched_customer_name",
        ],
    )
    write_csv(
        OUTPUT_DIR / "personal_and_renewal_view.csv",
        personal_and_renewal_rows,
        [
            "statement_month",
            "statement_date",
            "source_file",
            "section",
            "bucket",
            "policy_no",
            "product_type",
            "premium_year",
            "is_renewal",
            "premium",
            "gross_amount",
            "net_amount",
            "allocated_agent_code",
            "matched_agent_name",
            "matched_customer_name",
        ],
    )
    write_csv(
        OUTPUT_DIR / "monthly_agent_rollup.csv",
        monthly_rollup,
        [
            "statement_month",
            "agent_code",
            "agent_name",
            "agent_statement_items",
            "agent_statement_credit",
            "self_case_credit",
            "master_personal_or",
            "master_direct_or",
            "master_indirect_or",
            "master_total_or",
        ],
    )

    print("EPTS commission system build completed.")
    print(f"Processed PDFs: {len(pdf_files)}")
    print(f"Agent commission rows: {len(agent_details)}")
    print(f"Master OR rows: {len(enriched_master_rows)}")
    print(f"Customer map rows: {len(customer_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
