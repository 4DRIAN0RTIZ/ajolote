"""Estimated due dates of the monthly return. No I/O.

Sources:
- Day 17 of the following month (art. 113-E LISR, art. 5-D LIVA).
- Non-business days: art. 12 CFF. General vacations of the tax authorities count
  as business days for filing returns, so they are not listed here.
- Extra business days by the sixth digit of the RFC: art. 5.1 of the decree of
  26-Dec-2013.

Not applied: art. 12 CFF also extends payment deadlines that fall on a Friday.
The date computed here can therefore be earlier than the legal one, never later
because of that rule.
"""

from dataclasses import dataclass
from datetime import date, timedelta

DUE_DAY = 17
MONDAY = 0


def _nth_monday(year: int, month: int, number: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(MONDAY - first.weekday()) % 7 + 7 * (number - 1))


def holidays(year: int) -> set[date]:
    """Art. 12 CFF. 1 December (change of government) never affects a filing window."""
    return {
        date(year, 1, 1),
        _nth_monday(year, 2, 1),
        _nth_monday(year, 3, 3),
        date(year, 5, 1),
        date(year, 5, 5),
        date(year, 9, 16),
        _nth_monday(year, 11, 3),
        date(year, 12, 25),
    }


def extra_days(rfc: str) -> int:
    """1-2: 1 day, 3-4: 2, 5-6: 3, 7-8: 4, 9-0: 5."""
    digits = [c for c in rfc if c.isdigit()]
    sixth = int(digits[5])
    return ((sixth or 10) + 1) // 2


def _is_business_day(day: date, extra: frozenset[date] | set[date]) -> bool:
    return day.weekday() < 5 and day not in holidays(day.year) and day not in extra


def next_month(period: tuple[int, int]) -> tuple[int, int]:
    year, month = period
    return (year + 1, 1) if month == 12 else (year, month + 1)


def due_date(
    period: tuple[int, int], rfc: str, extra: frozenset[date] | set[date] = frozenset()
) -> date:
    day = date(*next_month(period), DUE_DAY)
    while not _is_business_day(day, extra):
        day += timedelta(days=1)
    for _ in range(extra_days(rfc)):
        day += timedelta(days=1)
        while not _is_business_day(day, extra):
            day += timedelta(days=1)
    return day


@dataclass(frozen=True)
class Status:
    period: tuple[int, int]
    due: date
    filed: date | None
    days_left: int  # negative once the date has passed


def statuses(
    first: tuple[int, int],
    today: date,
    filed: dict[tuple[int, int], date],
    rfc: str,
    extra: frozenset[date] | set[date] = frozenset(),
) -> list[Status]:
    """One entry per month from `first` to the current one."""
    result = []
    period = first
    while period <= (today.year, today.month):
        due = due_date(period, rfc, extra)
        result.append(Status(period, due, filed.get(period), (due - today).days))
        period = next_month(period)
    return result
