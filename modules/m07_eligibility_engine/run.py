"""Run from TenderAI with uv run python -m modules.m07_eligibility_engine.run --demo"""
import argparse
import json
import sys
from pathlib import Path

from pydantic import ValidationError
from .company import Company
from .engine import evaluate
from .rules import load_pages

HERE = Path(__file__).resolve().parent
UPLOADS = HERE.parents[1] / "uploads"
EXAMPLE = HERE / "company.example.json"
PROFILE = UPLOADS / "company.json"
REPORT = UPLOADS / "eligibility_report.json"


def print_report(report, compact=False):
    print(f"\n{report['company']} | {report['lot']} | {report['outcome']} on selected checks")
    print("  ".join(f"{status} {count}" for status, count in report["counts"].items()))
    for row in report["checks"]:
        if compact and row["status"] == "PASS" and row["id"] != "turnover":
            continue
        print(f"{row['status']:<6} p.{row['page']} {row['clause']}  {row['requirement']}")
        print(f"       {row['reason']}")
    print(report["scope"])


def demo(pages):
    # Use separate copies. Do not edit the user's profile or saved report.
    for label, amount in [("Boundary", 100_000_000), ("Below minimum", 99_999_999),
                          ("One unknown year", None)]:
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        data["name"] = label
        data["years"][1]["turnover_pkr"] = amount
        print_report(evaluate(Company.model_validate(data), pages), compact=True)


def main():
    parser = argparse.ArgumentParser(description="PSEB Phase-I educational eligibility check")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--demo", action="store_true", help="Run three fictional profiles.")
    actions.add_argument("--init", action="store_true", help="Create an editable local profile.")
    actions.add_argument("--profile", type=Path, help="Use a different company JSON file.")
    args = parser.parse_args()

    if args.init:
        UPLOADS.mkdir(parents=True, exist_ok=True)
        if PROFILE.exists():
            print("uploads/company.json already exists. No changes made.")
            return
        # Start with unknowns so sample declarations cannot become real answers.
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for key in data:
            data[key] = None
        data.update(name="Training company", lot="software", bidder_type="single",
                    years=[{"turnover_pkr": None, "proof": None} for _ in range(3)])
        with PROFILE.open("x", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print("Created uploads/company.json. Confirm lot and bidder_type before editing the facts.")
        return

    pages = load_pages(UPLOADS / "tender_pages.json")
    if args.demo:
        demo(pages)
        return

    path = args.profile or PROFILE
    if not path.is_file():
        raise ValueError("Create uploads/company.json first using --init, or pass --profile PATH.")
    if path.resolve() == REPORT.resolve():
        raise ValueError("Keep company input separate from the report path.")
    company = Company.model_validate_json(path.read_text(encoding="utf-8-sig"))
    report = evaluate(company, pages)
    print_report(report)
    REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Saved uploads/eligibility_report.json")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        main()
    except ValidationError as exc:
        for error in exc.errors(include_input=False, include_url=False):
            field = ".".join(str(x) for x in error["loc"]) or "profile"
            print(field, "-", error["msg"])
        raise SystemExit(1)
    except FileNotFoundError:
        raise SystemExit("Check uploads/tender_pages.json. Run Module 01 first.")
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Check stopped. {exc}")
