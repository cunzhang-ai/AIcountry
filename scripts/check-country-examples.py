"""Cross-check the published illustrations. This does not implement public decisions."""

from fractions import Fraction as F
import re
import runpy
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



class IntegratedBudget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = RESEARCH / "settlement/first-country-resource-account"
        cls.book = runpy.run_path(str(path / "country_budget.py"))
        text = (path / "03-a-country-under-pressure.md").read_text()
        cls.tables = [rows(p) for p in text.split("\n\n") if p.startswith("| ")]

    def test_bids_and_transfers(self):
        offers = list(self.book["operations"]().values())
        total = list(map(sum, zip(*offers)))
        for actual, printed in zip(offers + [total], self.tables[0], strict=True):
            self.assertEqual(actual + [sum(actual)], list(map(F, printed[1:])))
        costs, revenue, transfers = self.book["schedule"](1)
        self.assertEqual(sum(costs), F("1515.8"))
        self.assertEqual(sum(revenue), F("1523.8"))
        self.assertEqual(sum(t[2] for t in transfers), 195)
        self.assertEqual(self.book["topup"](14000) - self.book["topup"](30000), 8000)

    def test_published_paths(self):
        run = self.book["project"]
        def margins(**policy):
            return [margin for _, margin, _, _ in run(4, **policy)]
        results = [margins(closure=False), margins(rate=0), margins(),
                   [cash[0] for _, _, cash, _ in run(4)], margins(base=500)]
        for values, printed in zip(results, self.tables[1], strict=True):
            self.assertEqual(values, [F(x.replace("−", "-")) for x in printed[1:]])
        breach = self.book["first_breach"]
        self.assertEqual(breach(rate=0), 4)
        self.assertEqual(breach(base=500), 7)
        self.assertIsNone(breach(base=500, rate=F("0.026")))
        self.assertIsNone(breach())

    def test_adverse_revenue_and_refusal(self):
        run = self.book["project"]
        # A lower base and a blocked grant can happen at the same time.
        years = list(run(base=500, blocked=True))
        self.assertEqual(years[1][3][2], -2)
        self.assertEqual(years[2][1], -3)
        self.assertEqual(next(y for y, _, _, low in years if low[0] < 100), 7)
        # Even dropping the whole renewal cannot cover the recurring loss.
        self.assertEqual(list(run(3, rate=0, route=0))[-1][1], -8)

    def test_payment_before_receipt(self):
        run = self.book["project"]
        regular = list(run(2))[-1]
        held = list(run(2, blocked=True))[-1]
        self.assertEqual(regular[2], held[2])
        self.assertEqual(regular[3][2], F(14, 3))
        self.assertEqual(held[3][2], -2)
        self.assertEqual(self.book["first_breach"](blocked=True), 2)
        self.assertTrue(all(low[3] == 80 for _, _, _, low in run()))
        self.assertEqual(self.book["first_breach"](opening=(210, 20, 8, 99)), 1)

    def test_common_cause(self):
        riders = self.book["riders"]
        case = (COUNTRY / "C13/26-two-towns-one-budget.md").read_text()
        for _, cost, ordinary_loss, two_losses in rows(case):
            for available, reported in [(True, ordinary_loss), (False, two_losses)]:
                count = riders(int(cost), plant=False, driver=available)
                self.assertEqual(reported.split()[0], {8: "Eight", 12: "Twelve"}[count])
        self.assertEqual(riders(4, plant=False, shared_depot=True), 8)
        self.assertEqual(riders(4, plant=False, driver=False, relief=False), 8)

    def test_bridge_sequence(self):
        case = (COUNTRY / "C09/11-safe-infrastructure-and-mobility.md").read_text()
        for _, first, second, total in rows(case):
            costs = [sum(numbers(x)) for x in (first, second)]
            self.assertLessEqual(max(costs), 10)
            self.assertEqual(sum(costs), int(total))

    def test_restitution_is_not_double_recovery(self):
        case = (COUNTRY / "C08/03-criminal-justice-and-custody.md").read_text()
        loss = case.split("caused ")[1].split("## What if")[0]
        repair, covered, owed, paid, remaining = numbers(loss)
        self.assertEqual(repair - covered, owed)
        self.assertEqual(owed - paid, remaining)

    def test_care_cutoff(self):
        case = (COUNTRY / "C04/09/04-funding-portable-essential-support.md").read_text()
        case = case.split("Care must start by ")[1].split("The evening team")[0]
        times = [60 * int(h) + int(m) for h, m in re.findall(r"(\d\d):(\d\d)", case)]
        due, cutoff, payment, arrival = times
        travel = int(re.search(r"take (\d+) minutes", case)[1])
        self.assertEqual(due - travel, cutoff)
        self.assertLessEqual(payment, cutoff)
        self.assertEqual(payment + travel, arrival)

    def test_coordinated_offer(self):
        case = (COUNTRY / "C11/02-public-ai-capability.md").read_text()
        def minutes(clock):
            h, m = map(int, clock.split(":"))
            return h * 60 + m
        feasible = []
        for name, arrive, depart, printed in rows(case):
            gap = minutes(depart) - minutes(arrive)
            self.assertEqual(gap, numbers(printed)[0])
            if gap >= 6 + 2:
                feasible.append(name)
        self.assertEqual(feasible, ["Change both"])
        self.assertLess(minutes("17:46"), minutes("17:47"))
        self.assertEqual(minutes("18:04") - minutes("17:58") - 2, 4)

    def test_learning_after_closure(self):
        case = (COUNTRY / "C07/22-lifelong-learning-and-renewal.md").read_text()
        example = case.split("Assume a public programme")[1].split("If the course")[0]
        required, recognized, remaining, annual = numbers(example)
        self.assertEqual(required - recognized, remaining)
        self.assertGreater(remaining, annual)

    def test_access_to_a_test(self):
        case = (COUNTRY / "C05/07-production-learning-and-capacity.md").read_text()
        table = next(p for p in case.split("\n\n") if p.startswith("| Three independent"))
        for (_, total, share), setups in zip(rows(table), (3, 1), strict=True):
            self.assertEqual(120 * setups + 30 * 3, int(total))
            self.assertEqual(3 * int(share), int(total))
        self.assertLess(80 * 3, 90 + 210)


if __name__ == "__main__":
    unittest.main()
