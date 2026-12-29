"""Reproduce the fictional public cash and access comparison using exact fractions."""

from fractions import Fraction as F
from functools import cache
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
INVENTORY = HERE.parent / "commitments" / "inventory.json"
# Council portions of each bid. The unassigned balance is nationally paid.
LOCAL = {"D08": (3, 2), "L01": (10, 6), "L07": (196, 96),
         "L10": (6, 3), "R05": (15, 9), "R10": (10, 4)}
OWN = (140, 40)
OPENING = (210, 20, 8, 100)
MINIMUM = (100, 5, 2, 80)


@cache
def operations():
    rows = json.loads(INVENTORY.read_text(), parse_float=F)["functions"]
    bids = {row["id"]: row["proposed_book_cash_bid"] for row in rows}
    if len(rows) != len(bids) or not LOCAL.keys() <= bids.keys():
        raise ValueError("Check operating cost ownership")
    totals = {group: [0, 0, 0] for group in "DLRK"}
    for code, amount in bids.items():
        h, v = LOCAL.get(code, (0, 0))
        split = [amount - h - v, h, v]
        if min(split) < 0:
            raise ValueError(f"Double allocation of {code}")
        totals[code[0]] = [x + y for x, y in zip(totals[code[0]], split)]
    return totals


def topup(earnings, need=18000, basket=10000):
    return max(0, need - max(0, earnings - F(basket, 5)) / 2)


def schedule(year, *, closure=True, base=650, rate=F(2, 100), route=4):
    """Annual flows in millions. The first three payers are Treasury and councils."""
    national, harbor, valley = map(sum, zip(*operations().values()))
    grants = (harbor - OWN[0], valley - OWN[1])
    shock = closure and year >= 2
    levy = shock and year >= 3 and rate > 0
    wages = 2280 - (40 if shock else 0)
    contribution = F(wages, 10)
    extra = 500 * (topup(14000) - topup(30000)) / 1_000_000 if shock else 0
    personal = 600 - (6 if shock else 0)
    corporate = 200 - (6 if shock else 0)
    taxes = personal + corporate + 250 + F("65.8")
    new_tax = rate * base if levy else 0
    coupon, credits, backing = 5, 6, 1 + (4 if shock else 0)
    fund = coupon + credits + backing
    national_cost = national + F("29.75") + 180 + extra + 12 + route + int(levy)
    external_cost = (national_cost, harbor, valley, 237)
    external_income = (taxes + new_tax, *OWN, contribution)
    internal = [(0, 1, grants[0]), (0, 2, grants[1]), (0, 3, fund), (3, 0, 3)]
    return external_cost, external_income, internal


def project(years=10, *, opening=OPENING, blocked=False, **policy):
    """Negative balances describe unmet funding. They confer no right to draw."""
    cash = list(map(F, opening))
    for year in range(1, years + 1):
        costs, income, transfers = schedule(year, **policy)
        start = cash.copy()
        low = start.copy()
        for month in range(1, 13):
            # Treasury and insurance pay their bills and irrevocably release
            # internal transfers. Insurance receives backing after paying.
            for payer in (0, 3):
                cash[payer] -= F(costs[payer], 12)
            after_bills = []
            for payer, receiver, amount in transfers:
                cash[payer] -= F(amount, 12)
                late = blocked and receiver == 2 and year == 2 and month == 1
                if receiver in (0, 3) or late:
                    after_bills.append((receiver, amount))
                else:
                    cash[receiver] += F(amount, 12)
            for town in (1, 2):
                cash[town] -= F(costs[town], 12)
            low = list(map(min, low, cash))
            for receiver, amount in after_bills:
                cash[receiver] += F(amount, 12)
            for payer, amount in enumerate(income):
                cash[payer] += F(amount, 12)
        margin = sum(income) - sum(costs)
        if sum(cash) - sum(start) != margin:
            raise ValueError("Unmatched internal payment")
        yield year, margin, tuple(cash), tuple(low)


def riders(offer, *, plant=True, driver=True, relief=True, shared_depot=False):
    """The offers differ in additional independent crews, not in clinic capacity."""
    if offer not in (2, 3, 4):
        raise ValueError("Choose a listed contract")
    independent = offer >= 3 and (driver or (offer == 4 and relief))
    depot_open = plant or not shared_depot
    return 8 + 4 * (plant or (independent and depot_open))


def first_breach(**policy):
    return next((y for y, _, _, low in project(**policy)
                 if any(a < b for a, b in zip(low, MINIMUM))), None)


if __name__ == "__main__":
    for name, policy in [("Steady", dict(closure=False)), ("Unchanged", dict(rate=0)),
                         ("Later levy", {}), ("Weak", dict(base=500)),
                         ("Blocked", dict(blocked=True))]:
        print(name, "first breach", first_breach(**policy))
        for year, margin, cash, low in project(**policy):
            print(year, "margin", float(margin), "Treasury close", float(cash[0]),
                  "minimum by payer", [round(float(x), 3) for x in low])
