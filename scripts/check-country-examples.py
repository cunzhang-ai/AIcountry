"""Cross-check the published illustrations. This does not implement public decisions."""

import re
import unittest
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1] / "research"
COUNTRY = RESEARCH / "country"
BUS = (COUNTRY / "C13/24-the-last-bus.md").read_text(encoding="utf-8")


def rows(text):
    """Read data rows of the single simple Markdown table in an example."""
    return [[cell.strip() for cell in row.strip("|").split("|")]
            for row in text.splitlines() if row.startswith("| ")][1:]


def numbers(text):
    return [int(n) for n in re.findall(r"\d+", text.replace(",", ""))]


def ballot(yes, no, *, certified=True, stayed=False):
    if not certified or stayed:
        return "pending"
    return "project" if yes > no else "baseline"


class CountryExamples(unittest.TestCase):
    def test_last_connection(self):
        times = [60 * int(h) + int(m) for h, m in re.findall(r"(\d\d):(\d\d)", BUS)]
        arrival, departure, ready, change, extra = times
        self.assertEqual(ready - arrival, 6)
        self.assertEqual([t - ready for t in (departure, change, extra)], [-3, 2, 6])

    def test_local_choice(self):
        tally = next(p for p in BUS.split("\n\n") if "eligible electors" in p)
        electorate, yes, no, invalid, absent = numbers(tally.split(".")[0])
        self.assertEqual(yes + no + invalid + absent, electorate)
        self.assertEqual(ballot(yes, no), "project")
        self.assertEqual(ballot(no, yes), "baseline")
        self.assertEqual(ballot(no, no), "baseline")
        self.assertEqual(ballot(0, 0), "baseline")
        self.assertEqual(ballot(yes, no, certified=False), "pending")
        self.assertEqual(ballot(yes, no, stayed=True), "pending")

    def test_local_budget(self):
        budget = int(re.search(r"(\d+) units of uncommitted", BUS)[1])
        for (_, costs, outcome), expected in zip(rows(BUS), [4, 2, 10, 1, 10], strict=True):
            balance = budget - sum(numbers(costs))
            self.assertEqual(balance, expected)
            self.assertEqual(numbers(outcome), [balance])

    def test_assembly_majority(self):
        sitting = (COUNTRY / "C03/05/01-legislative-continuity-and-quorum.md").read_text()
        seats, sponsors, failed, elected = numbers(sitting.split("**Test case")[1].split("Adopt prospectively")[0])
        self.assertGreater(2 * sponsors, seats)
        self.assertLessEqual(2 * failed, seats)
        self.assertGreater(2 * elected, seats)

    def test_recurring_finance(self):
        statement = (COUNTRY / "C06/01-revenue-and-budget.md").read_text()
        revenue, due, access, gap, gross, cost, total = [
            int(row[-1].replace("−", "-")) for row in rows(statement)]
        self.assertEqual(revenue + due + access, gap)
        self.assertEqual(gap + gross + cost, total)
        self.assertEqual(total, 0)
        self.assertEqual(gap + 2 + cost, -1)  # Earnings only, no gains.

    def test_first_budget(self):
        table = rows((RESEARCH / "OPERATING-BLUEPRINT.md").read_text())
        for period, shortfall in [(1, 0), (2, 1)]:
            restricted, free, repair, left, optional = [
                int(row[period].replace("−", "-")) for row in table]
            self.assertEqual(restricted, 2)
            self.assertEqual(free + repair, left)
            self.assertEqual(optional - left, shortfall)

    def test_repair_capacity(self):
        case = (COUNTRY / "C13/25-repairing-occupied-homes.md").read_text()
        need, stock, reserved, closed, split = [int(row[-1]) for row in rows(case)]
        available = stock - reserved - closed
        self.assertEqual(available, need - 1)
        self.assertEqual(available - split, 1)
        self.assertEqual(need - split, 2)

    def test_shared_capacity(self):
        case = (COUNTRY / "C09/17/02-capacity-conditions-and-costs.md").read_text()
        total, renewal, extra, each = numbers(case.split("Suppose work costing")[1].split("before credits")[0])
        self.assertEqual(total - renewal, extra)
        self.assertEqual(extra, each * 2)


if __name__ == "__main__":
    unittest.main()
