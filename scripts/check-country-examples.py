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


class EverydayDecisions(unittest.TestCase):
    def test_usable_money_before_rent(self):
        case = (COUNTRY / "C13/27-a-stolen-phone-and-rent-due.md").read_text()
        loss, opening, food, _, _, rent, _, _ = numbers(case.split("The thief uses it to send")[1].split("A specialist visit")[0])
        situations = rows(case)
        self.assertEqual(len(situations), 4)
        for row, early_access in zip(situations, [True, False, False, False], strict=True):
            bank, due, paid, bought, received, short = map(int, row[1:])
            self.assertEqual(bank, opening if early_access else opening - loss)
            self.assertEqual(due, max(0, food + rent - bank))
            self.assertLessEqual(paid, due)
            self.assertEqual(bought, food)
            self.assertEqual(received, min(rent, bank + paid - bought))
            self.assertEqual(short, rent - received)
        self.assertEqual([int(row[-1]) for row in situations], [0, 0, 0, 20])

    def test_provider_loss(self):
        case = (COUNTRY / "C06/24/03-client-property-and-payments.md").read_text()
        loss, credit, recovery, net, retained = numbers(
            case.split("Suppose a thief sends")[1].split("The scam ceiling")[0])
        self.assertEqual(loss, credit)
        self.assertEqual(credit, retained)
        self.assertEqual(credit - recovery, net)
        joined = (COUNTRY / "C13/27-a-stolen-phone-and-rent-due.md").read_text()
        text = joined.split("On Tuesday in the second row")[1].split("It cannot assume")[0]
        self.assertEqual(numbers(text), [credit, recovery, net, int(rows(joined)[1][3])])

    def test_council_recount(self):
        case = (COUNTRY / "C03/13/05-receipt-count-and-vacancies.md").read_text()
        tally = case.split("provisional total shows")[1].split("If the originals conflict")[0]
        a, b, q1, d1, q2, d2, first, second, corrected, alternative = numbers(
            re.sub(r'\]\([^)]*\)', ']', tally))
        self.assertEqual((q1, d1, q2, d2), (a, 9, b, 9))
        self.assertEqual(first + second, corrected)
        self.assertEqual(first + alternative, b)
        # No tie draw is needed. A list cannot win more seats than it can fill.
        for votes, limits, expected in [
            ([a, b], [5, 5], [5, 4]),
            ([a, corrected], [5, 5], [4, 5]),
            ([a, corrected], [5, 4], [5, 4]),
        ]:
            won = [0, 0]
            for seat in range(9):
                if seat == 8:
                    self.assertEqual(won, [4, 4])
                quotients = [F(v, 2 * n + 1) if n < cap else 0
                             for v, n, cap in zip(votes, won, limits, strict=True)]
                self.assertNotEqual(*quotients)
                won[quotients.index(max(quotients))] += 1
            self.assertEqual(won, expected)

    def test_trial_shift(self):
        text = (COUNTRY / "C05/12/01-status-and-agreement.md").read_text()
        case = text.split("### How much does the bakery owe?")[1].split("These figures")[0]
        practice, setup, orders, rate, full, admitted, paid, missing, total, sold = numbers(
            re.sub(r'\]\([^)]*\)', ']', case))
        per_minute = F(rate, 60)
        self.assertEqual(admitted, orders)
        self.assertEqual(full, (setup + orders) * per_minute)
        self.assertEqual(paid, admitted * per_minute)
        self.assertEqual(missing, full - paid)
        self.assertEqual(total, practice + setup + orders)
        self.assertEqual(sold, total * per_minute)

    def test_warning_and_transport(self):
        text = (COUNTRY / "C10/13/07-accessible-evacuation-and-protected-transport.md").read_text()
        case = text.split("In this fictional exercise")[1].split("**Change one fact.**")[0]
        times = [60 * int(h) + int(m) for h, m in re.findall(r"(\d\d):(\d\d)", case)]
        start, deadline, last, late, second, reached, early = times
        ride, boarding, available, outreach = numbers(
            case.split("Allow ")[1].split("including travel")[0])
        self.assertEqual(deadline - start - boarding - ride, available)
        self.assertEqual(last, start + 2 * outreach)
        self.assertEqual(reached, max(start, second) + outreach)
        self.assertEqual([late, early], [t + boarding + ride for t in (last, reached)])
        self.assertLess(early, deadline)
        self.assertGreater(late, deadline)


class FutureChoices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = RESEARCH / "settlement/first-country-resource-account/river_scenario.py"
        cls.model = runpy.run_path(str(path))
        cls.river = (COUNTRY / "C13/28-twenty-years-on-the-river.md").read_text()

    def test_river_scenarios(self):
        project = self.model["project"]
        paths = [list(project(reform=False)), list(project()),
                 list(project(collected=F(4, 5)))]
        self.assertEqual([next((r.year for r in p if r.margin < 0), None)
                          for p in paths], [14, None, 15])
        for row in rows(self.river):
            year, people, older, workers, *margins = [
                F(x.replace(",", "").replace("−", "-")) for x in row]
            point = paths[0][int(year)]
            self.assertEqual([point.residents, point.older, point.workers],
                             [people, older, workers])
            self.assertEqual(margins, [p[int(year)].margin for p in paths])
        self.assertEqual(list(project(collected=F(4, 5), rate=F(32, 100)))[-1].margin, 0)

    def test_reserve_and_unfilled_shifts(self):
        path = list(self.model["project"](collected=F(4, 5), care_team_limit=900))
        first = self.model["first_gap"]
        self.assertEqual([first(path, annual_project_cost=v) for v in (0, 3, 6)],
                         [19, 18, 15])
        old = list(self.model["project"](reform=False))
        self.assertEqual([first(old, annual_project_cost=v) for v in (0, 3, 6)],
                         [17, 16, 14])
        with self.assertRaises(ValueError):
            first(path, annual_project_cost=7)
        self.assertEqual(sum(r.margin for r in path[15:18]), -F("10.41"))
        self.assertEqual(path[20].earned_backing, 40)
        self.assertEqual(path[20].extra_hours, 1_200_000)
        self.assertEqual(path[20].hours_missing, 120_000)
        self.assertEqual(path[20].obligations, 238)

    def test_school_capacity(self):
        case = (COUNTRY / "C15/02-paying-for-change-across-generations.md").read_text()
        first, second = rows(case)
        care, teaching, low, high = map(int, second[1:])
        self.assertEqual((low, high), (care, care + teaching))
        self.assertEqual(int(first[1]) + 6 + 24, high)
        self.assertEqual(52 - 40, numbers(first[-1])[-1])
        self.assertEqual(int(first[1]) + 25, 37)

    def test_library_offer(self):
        case = (COUNTRY / "C16/02-play-and-culture.md").read_text()
        kits, workshops = rows(case)
        equipment, setup, desk, supplies, repairs = numbers(kits[1])
        self.assertEqual(4 * equipment + 2 * setup + 4 * desk + supplies + repairs,
                         numbers(kits[2])[0])
        artist, materials, support = numbers(workshops[1])
        self.assertEqual(10 * artist + materials + support, numbers(workshops[2])[0])
        start, finish, first, second, close = [
            int(h) * 60 + int(m) for h, m in re.findall(r"(\d\d):(\d\d)", case)[:5]]
        self.assertEqual(finish - max(start, first, second), 25)
        self.assertEqual(close - 10 - max(first, second), 75)

    def test_science_commitment(self):
        case = (COUNTRY / "C17/02-replication-and-correction.md").read_text()
        amounts = [list(map(int, row[1:])) for row in rows(case)]
        for annual in amounts:
            self.assertEqual(sum(annual[:-1]), annual[-1])
        self.assertEqual([sum(col) for col in zip(*amounts[:-1], strict=True)], amounts[-1])
        self.assertEqual(amounts[-1], [100] * 5 + [500])

    def test_low_wage_choices(self):
        case = (COUNTRY / "C18/02-a-budget-with-almost-no-wages.md").read_text()
        table = [[F(v.strip("*")) for v in row[1:]] for row in rows(case)]
        outcomes = list(zip(*table, strict=True))
        self.assertEqual(len(outcomes), 4)
        for i, col in enumerate(outcomes):
            self.assertEqual(sum(col[:4]), col[4])
            self.assertEqual(sum(col[5:11]), col[11])
            self.assertEqual(col[11] - col[4] - col[12], col[13])
            self.assertEqual(col[5], (10 + 2 * (i % 2)) * 4)
            self.assertEqual(col[8] - col[3], F("7.8"))
        self.assertEqual([col[10] for col in outcomes], [13, 5, 6, 0])
        self.assertEqual(outcomes[-1][12], 2)
        self.assertEqual(outcomes[-1][13] + outcomes[-1][3], F("0.2"))

    def test_route_and_workshop(self):
        case = (COUNTRY / "C19/01-an-hour-after-school.md").read_text()
        for _, travel, play, first, later in rows(case):
            self.assertEqual(numbers(travel)[0] + numbers(play)[0] + 8 + 4, 60)
            self.assertLessEqual(int(first), 12)
            self.assertLessEqual(int(later), 3)
        case = (COUNTRY / "C19/02-the-village-and-its-hamlets.md").read_text()
        for _, station, each, total in rows(case):
            self.assertEqual(int(station) + 2 * 2 * int(each), int(total))

    def test_shared_river(self):
        case = (COUNTRY / "C20/02-one-river-three-countries.md").read_text()
        costs = [list(map(int, row[1:])) for row in rows(case)]
        self.assertEqual([sum(col) for col in zip(*costs[:-1], strict=True)], costs[-1])
        self.assertEqual(costs[-1], [8, 4])
        new, old, last = [int(h)*60 + int(m)
                          for h, m in re.findall(r"(\d\d):(\d\d)", case)[:3]]
        self.assertEqual([old - new, last - new], [40, 20])
        prose = re.sub(r"\]\([^)]*\)", "]", case)
        available, committed, protected = numbers(
            prose.split("dry-season account shows")[1].split("Ten extra")[0])
        self.assertEqual(available - committed - protected - 10, -5)


if __name__ == "__main__":
    unittest.main()
