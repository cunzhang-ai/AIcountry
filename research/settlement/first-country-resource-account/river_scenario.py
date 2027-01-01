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


def first_gap(years, *, annual_project_cost=3):
    """Ring-fence all five payments before starting. Later surpluses are committed."""
    path = list(years)
    if [r.year for r in path] != list(range(21)):
        raise ValueError("Supply each year from 0 to 20 once, in order")
    for item in path[:11]:
        if item.margin < 0:
            return item.year
    available = min(path[9].margin, 18) + min(path[10].margin, 12)
    if not 0 <= annual_project_cost * 5 <= available:
        raise ValueError("Insufficient or invalid project allocation")
    reserve = available - annual_project_cost * 5
    for item in path[11:]:
        reserve += min(0, item.margin)
        if reserve < 0:
            return item.year
    return None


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
