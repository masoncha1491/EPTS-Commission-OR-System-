#!/usr/bin/env python3
import csv
import json
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
DATA_JS_PATH = OUTPUT_DIR / "agent_lookup_data.js"


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def to_float(value: str) -> float:
    if not value:
        return 0.0
    return float(value)


def sort_months_desc(months: list[str]) -> list[str]:
    return sorted({month for month in months if month}, reverse=True)


def agent_display_name(agent_code: str, agent_name: str) -> str:
    if agent_name:
        return agent_name
    if agent_code == "723100":
        return "EPTS MANSION SDN BHD"
    return f"Agent {agent_code}"


def build_data() -> dict:
    commission_rows = read_csv(OUTPUT_DIR / "agent_commission_details.csv")
    master_rows = read_csv(OUTPUT_DIR / "epts_master_or_details.csv")
    rollup_rows = read_csv(OUTPUT_DIR / "monthly_agent_rollup.csv")

    agent_names: dict[str, str] = {"723100": "EPTS MANSION SDN BHD"}
    agent_months: dict[str, set[str]] = defaultdict(set)
    commission_by_agent_month: dict[tuple[str, str], list[dict]] = defaultdict(list)
    overriding_by_agent_month: dict[tuple[str, str], list[dict]] = defaultdict(list)
    summary_by_agent_month: dict[tuple[str, str], dict] = {}
    premium_year_by_agent_month_policy: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    premium_year_by_agent_policy: dict[tuple[str, str], set[str]] = defaultdict(set)

    for row in commission_rows:
        agent_code = row["agent_code"]
        if row.get("agent_name"):
            agent_names[agent_code] = row["agent_name"]
        if row.get("statement_month"):
            agent_months[agent_code].add(row["statement_month"])
        commission_by_agent_month[(agent_code, row["statement_month"])].append(row)

    for row in master_rows:
        agent_code = row["allocated_agent_code"]
        matched_name = row.get("matched_agent_name", "")
        if matched_name:
            agent_names[agent_code] = matched_name
        if row.get("statement_month"):
            agent_months[agent_code].add(row["statement_month"])
        if row.get("premium_year"):
            premium_year_by_agent_month_policy[(agent_code, row["statement_month"], row["policy_no"])].add(row["premium_year"])
            premium_year_by_agent_policy[(agent_code, row["policy_no"])].add(row["premium_year"])
        overriding_by_agent_month[(agent_code, row["statement_month"])].append(
            {
                "statement_month": row["statement_month"],
                "section": row["section"],
                "bucket": row["bucket"],
                "policy_no": row["policy_no"],
                "product_type": row["product_type"],
                "premium_year": row["premium_year"],
                "is_renewal": row["is_renewal"],
                "premium": row["premium"],
                "gross_amount": row["gross_amount"],
                "net_amount": row["net_amount"],
                "relationship_code": row["relationship_code"],
                "relationship_amount": row["relationship_amount"],
                "customer_name": row["matched_customer_name"],
                "source_file": row["source_file"],
            }
        )

    for row in rollup_rows:
        agent_code = row["agent_code"]
        if row.get("agent_name"):
            agent_names[agent_code] = row["agent_name"]
        if row.get("statement_month"):
            agent_months[agent_code].add(row["statement_month"])
        summary_by_agent_month[(agent_code, row["statement_month"])] = {
            "statement_month": row["statement_month"],
            "agent_statement_items": int(row["agent_statement_items"]),
            "agent_statement_credit": to_float(row["agent_statement_credit"]),
            "self_case_credit": to_float(row["self_case_credit"]),
            "master_personal_or": to_float(row["master_personal_or"]),
            "master_direct_or": to_float(row["master_direct_or"]),
            "master_indirect_or": to_float(row["master_indirect_or"]),
            "master_total_or": to_float(row["master_total_or"]),
        }

    all_agent_codes = sorted(set(agent_names) | {code for code, _ in commission_by_agent_month} | {code for code, _ in overriding_by_agent_month})
    agent_lookup = []
    records = {}

    for agent_code in all_agent_codes:
        name = agent_names.get(agent_code, "")
        display_name = agent_display_name(agent_code, name)
        months = sort_months_desc(list(agent_months.get(agent_code, set())))
        records[agent_code] = {
            "agent_code": agent_code,
            "agent_name": name,
            "display_name": display_name,
            "months": {},
        }
        for month in months:
            summary = summary_by_agent_month.get(
                (agent_code, month),
                {
                    "statement_month": month,
                    "agent_statement_items": 0,
                    "agent_statement_credit": 0.0,
                    "self_case_credit": 0.0,
                    "master_personal_or": 0.0,
                    "master_direct_or": 0.0,
                    "master_indirect_or": 0.0,
                    "master_total_or": 0.0,
                },
            )
            commission_items = []
            for row in sorted(
                commission_by_agent_month.get((agent_code, month), []),
                key=lambda item: (item["policy_no"], item["customer_name"]),
            ):
                month_years = sorted(
                    premium_year_by_agent_month_policy.get((agent_code, month, row["policy_no"]), set()),
                    key=lambda value: int(value),
                )
                fallback_years = sorted(
                    premium_year_by_agent_policy.get((agent_code, row["policy_no"]), set()),
                    key=lambda value: int(value),
                )
                resolved_years = month_years or fallback_years
                resolved_year_text = ", ".join(resolved_years)
                is_renewal_hint = any(int(year) > 1 for year in resolved_years) if resolved_years else False
                commission_items.append(
                    {
                        "statement_month": row["statement_month"],
                        "policy_no": row["policy_no"],
                        "product_type": row["product_type"],
                        "customer_name": row["customer_name"],
                        "credit": row["credit"],
                        "is_self_case": row["is_self_case"],
                        "source_file": row["source_file"],
                        "premium_year_hint": resolved_year_text,
                        "is_renewal_hint": "Y" if is_renewal_hint else "N",
                    }
                )
            overriding_items = sorted(
                overriding_by_agent_month.get((agent_code, month), []),
                key=lambda row: (row["section"], row["policy_no"], row["customer_name"]),
            )

            commission_total = sum(to_float(row["credit"]) for row in commission_items)
            renewal_commission_total = sum(
                to_float(row["credit"]) for row in commission_items if row["is_renewal_hint"] == "Y"
            )
            overriding_total = sum(to_float(row["net_amount"]) for row in overriding_items)
            renewal_total = sum(to_float(row["net_amount"]) for row in overriding_items if row["is_renewal"] == "Y")
            non_renewal_overriding_total = sum(
                to_float(row["net_amount"]) for row in overriding_items if row["is_renewal"] != "Y"
            )
            first_year_or_total = sum(to_float(row["net_amount"]) for row in overriding_items if row["bucket"] == "first_year_or")
            personal_or_count = sum(1 for row in overriding_items if row["section"] == "personal_or")
            direct_or_count = sum(1 for row in overriding_items if row["section"] == "direct_or")
            indirect_or_count = sum(1 for row in overriding_items if row["section"] == "indirect_or")

            records[agent_code]["months"][month] = {
                "summary": {
                    **summary,
                    "commission_total_check": commission_total,
                    "renewal_commission_total": renewal_commission_total,
                    "overriding_total_check": overriding_total,
                    "renewal_overriding_total": renewal_total,
                    "non_renewal_overriding_total": non_renewal_overriding_total,
                    "first_year_overriding_total": first_year_or_total,
                    "personal_or_count": personal_or_count,
                    "direct_or_count": direct_or_count,
                    "indirect_or_count": indirect_or_count,
                    "reference_total_credit": summary["agent_statement_credit"] + summary["master_total_or"],
                },
                "commission_details": commission_items,
                "overriding_details": overriding_items,
            }

        agent_lookup.append(
            {
                "agent_code": agent_code,
                "agent_name": name,
                "display_name": display_name,
                "months": months,
                "search_text": f"{agent_code} {display_name}".upper(),
            }
        )

    return {
        "title": "Agent commission and OR Report",
        "generated_files_path": "output/agent_lookup_data.js",
        "agents": agent_lookup,
        "records": records,
    }


def main() -> int:
    data = build_data()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    payload = "window.EPTS_AGENT_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n"
    DATA_JS_PATH.write_text(payload, encoding="utf-8")
    print(f"HTML data file created: {DATA_JS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
