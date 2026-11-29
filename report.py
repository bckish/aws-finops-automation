#!/usr/bin/env python3
"""Create a Cost Explorer report; default to a synthetic offline fixture."""
import argparse
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

def aggregate(pages):
    totals = defaultdict(Decimal)
    for page in pages:
        for period in page["ResultsByTime"]:
            for row in period["Groups"]:
                amount = row["Metrics"]["UnblendedCost"]
                if amount["Unit"] != "USD":
                    raise ValueError("expected USD costs; do not mix currencies")
                value = Decimal(amount["Amount"])
                if not value.is_finite():
                    raise ValueError("non-finite cost")
                totals[row["Keys"][0]] += value
    return sorted(totals.items(), key=lambda item: (-item[1], item[0]))


def cost_pages(client, start, end):
    params = dict(TimePeriod={"Start": start.isoformat(), "End": end.isoformat()}, Granularity="MONTHLY", Metrics=["UnblendedCost"], GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}])
    seen = set()
    while True:
        page = client.get_cost_and_usage(**params)
        yield page
        token = page.get("NextPageToken")
        if not token:
            return
        if token in seen:
            raise ValueError("repeated page token")
        seen.add(token)
        params["NextPageToken"] = token


def render(start, end, costs, synthetic=True):
    label = "Synthetic offline cost report" if synthetic else "AWS cost report"
    lines = [f"# {label} ({start} to {end}, end exclusive)", "", "| Service | Cost (USD) |", "| --- | ---: |"]
    for service, amount in costs:
        service = service.replace("|", "\\|").replace("\n", " ").replace("\r", " ")
        lines.append(f"| {service} | ${amount:,.2f} |")
    lines.append(f"| **Total** | **${sum((amount for _, amount in costs), Decimal(0)):,.2f}** |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixture", type=Path)
    mode.add_argument("--live", action="store_true", help="Explicitly request potentially billable Cost Explorer API calls")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--output", type=Path, default=Path("reports/cost-report.md"))
    args = parser.parse_args()
    if not 1 <= args.days <= 366:
        parser.error("days must be in [1,366]")
    if args.live:
        import boto3
        end = date.today()
        start = end - timedelta(days=args.days)
        pages = cost_pages(boto3.client("ce"), start, end)
    else:
        fixture = args.fixture or Path(__file__).with_name("fixtures") / "synthetic-cost.json"
        data = json.loads(fixture.read_text(encoding="utf-8"))
        start, end, pages = date.fromisoformat(data["start"]), date.fromisoformat(data["end"]), data["pages"]
    report = render(start, end, aggregate(pages), synthetic=not args.live)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
