import json
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from report import aggregate, cost_pages, render


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((Path(__file__).parent / "fixtures/synthetic-cost.json").read_text())

    def test_all_months_and_pages(self):
        client = Mock()
        client.get_cost_and_usage.side_effect = self.fixture["pages"]
        costs = aggregate(cost_pages(client, date(2026, 1, 20), date(2026, 2, 20)))
        self.assertEqual(costs, [("Compute", Decimal("15.30")), ("Storage", Decimal("2.35")), ("Credit", Decimal("-1.05"))])
        self.assertEqual(client.get_cost_and_usage.call_count, 2)
        self.assertEqual(client.get_cost_and_usage.call_args.kwargs["NextPageToken"], "page-2")
        self.assertIn("**$16.60**", render("2026-01-20", "2026-02-20", costs))

    def test_currency_mismatch(self):
        self.fixture["pages"][0]["ResultsByTime"][0]["Groups"][0]["Metrics"]["UnblendedCost"]["Unit"] = "EUR"
        with self.assertRaises(ValueError):
            aggregate(self.fixture["pages"])

    def test_repeated_page_token(self):
        client = Mock()
        client.get_cost_and_usage.return_value = self.fixture["pages"][0]
        with self.assertRaises(ValueError):
            list(cost_pages(client, date(2026, 1, 20), date(2026, 2, 20)))

    def test_empty_report(self):
        self.assertIn("**$0.00**", render("start", "end", aggregate([])))
