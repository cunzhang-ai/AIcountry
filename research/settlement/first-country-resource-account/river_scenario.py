"""Illustrative annual flows for C13/28. Run with Python 3.10 or later."""

from dataclasses import dataclass
from fractions import Fraction as F


@dataclass(frozen=True)
class Year:
    year: int
    residents: int
    older: int
    workers: int
    wages: F
    taxable_capital: F
    earned_backing: F
    obligations: F
    margin: F
    extra_hours: int
    hours_missing: int


def project(*, reform=True, collected=F(1), rate=F(28, 100),
            net_departures=500, care_team_limit=1000):
    """Year zero to twenty. Amounts in millions. Use fractions for rates."""
    if not (0 <= collected <= 1 and 0 <= rate <= 1) or care_team_limit < 0:
        raise ValueError("Invalid collection, tax rate or staffing assumption")
    for t in range(21):
        people = 100_000 - (250 + net_departures) * t
        older = 20_000 + 500 * t
        workers = 60_000 - 1_000 * t
        if people < max(older, workers):
            raise ValueError("Inconsistent population assumptions")
        # Jobs are a separate assumption. Working and older groups can overlap.
        wages = F(workers * (40 - t), 4000)
        changed = reform and t >= 11
        capital = (100 + 20 * t) * (collected if changed else 1)
        general = wages / 5 + capital * (rate if changed else F(1, 5)) + 50
        backing = 60 - wages / 10
        hours = 100 * t * 600
        # A staff shortage never reduces the cost of the duty in this estimate.
        missing = max(0, hours - care_team_limit * 1200)
        care = F(hours * 20, 1_000_000)
        other = 120 + care + F(8, 5) * t + (2 if changed else 0)
        yield Year(t, people, older, workers, wages, capital, backing,
                   other + 60, general - backing - other, hours, missing)


@dataclass(frozen=True)
class Training:
    """Two paid cohorts. Only verified additional workers count toward cover."""
    start: int = 17
    placed: int = 50

    def __post_init__(self):
        if self.start < 11 or not 0 <= self.placed <= 50:
            raise ValueError("Invalid start or placements per cohort")

    @property
    def cost(self):
        return F(2 * 50 * 50_000, 1_000_000)

    def uncovered(self, point):
        ready = min(2, max(0, point.year - self.start - 1))
        return max(0, point.hours_missing - ready * self.placed * 1200)


def with_correction(*, start=18, collected=F(4, 5)):
    """Hold earlier collections fixed. Only future receipts change."""
    if not 11 <= start <= 20:
        raise ValueError("Correction must start within the post-reform years")
    before = project(collected=F(4, 5), care_team_limit=900)
    after = project(collected=collected, rate=F(32, 100), care_team_limit=900)
    for old, new in zip(before, after, strict=True):
        yield old if old.year < start else new


def balances(years, *, contract_cost, training=None):
    """Reserve the full contract and any training costs in year ten. Later surpluses are committed."""
    path = list(years)
    if [r.year for r in path] != list(range(21)):
        raise ValueError("Supply each year from 0 to 20 once, in order")
    if any(item.margin < 0 for item in path[:11]):
        raise ValueError("Earlier deficits must be resolved before commitment")
    available = min(path[9].margin, 18) + min(path[10].margin, 12)
    if training is not None:
        available -= training.cost
    if not 0 <= contract_cost <= available:
        raise ValueError("Insufficient or invalid project allocation")
    reserve = available - contract_cost
    for item in path[11:]:
        reserve += min(0, item.margin)
        # A negative result is cumulative unmet need, never assumed borrowing.
        yield item.year, reserve


def first_gap(years, *, annual_project_cost=3, training=None):
    """First uncovered year for a level five-year offer."""
    path = list(years)
    if [row.year for row in path] != list(range(21)):
        raise ValueError("Supply each year from 0 to 20 once, in order")
    for item in path[:11]:
        if item.margin < 0:
            return item.year
    account = balances(path, contract_cost=5 * annual_project_cost, training=training)
    return next((year for year, remaining in account if remaining < 0), None)


if __name__ == "__main__":
    print("Year  Residents  Workers  Old taxes  Revised  Weaker base  Missing hours")
    old = project(reform=False)
    weak = list(project(collected=F(4, 5), care_team_limit=900))
    for a, b, c in zip(old, project(), weak, strict=True):
        print(f"{a.year:4} {a.residents:10} {a.workers:8} {float(a.margin):10.3f}"
              f" {float(b.margin):8.3f} {float(c.margin):12.3f} {c.hours_missing:14}")
    for cost in (0, 3, 6):
        print(f"Weaker receipts, {cost} per year reserved for the project,"
              f" first uncovered year {first_gap(weak, annual_project_cost=cost)}")

    for course in (Training(), Training(placed=40), Training(start=18)):
        print(f"Start {course.start}, {course.placed} placed per cohort,"
              f" first uncovered cash year with route {first_gap(weak, training=course)},"
              f" hours missing in years 19 and 20: {[course.uncovered(p) for p in weak[-2:]]}")

    for base in (F(4, 5), F(3, 4)):
        for bid in (0, 13, 15):
            path = with_correction(collected=base)
            account = dict(balances(path, contract_cost=bid, training=Training()))
            print(f"Year 18 correction at {float(base):.0%} base, bid {bid},"
                  f" balances at 17 and 20: {float(account[17]):.3f}, {float(account[20]):.3f}")
