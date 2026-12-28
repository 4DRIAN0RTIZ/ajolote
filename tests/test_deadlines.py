from datetime import date

import pytest

from ajolote.deadlines import due_date, extra_days, holidays, statuses

# Public SAT test RFC patterns with the sixth digit adjusted (fictitious).
def rfc(digit):
    return f"XOJI74091{digit}U48"


def test_required_examples():
    assert due_date((2026, 7), rfc(7)) == date(2026, 8, 21)
    assert due_date((2026, 12), rfc(7)) == date(2027, 1, 22)


@pytest.mark.parametrize(
    "digit, days",
    [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3), (6, 3), (7, 4), (8, 4), (9, 5), (0, 5)],
)
def test_extra_days_by_sixth_numeric_digit(digit, days):
    assert extra_days(rfc(digit)) == days


def test_sixth_digit_of_a_company_rfc():
    assert extra_days("EKU9003173C9") == 4  # digits 900317 -> 7


def test_holidays_are_computed_per_year():
    assert holidays(2026) == {
        date(2026, 1, 1), date(2026, 2, 2), date(2026, 3, 16), date(2026, 5, 1),
        date(2026, 5, 5), date(2026, 9, 16), date(2026, 11, 16), date(2026, 12, 25),
    }
    assert date(2027, 3, 15) in holidays(2027)


def test_holidays_and_extra_days_push_the_date():
    # November 2025: the 17th is the third Monday, a holiday.
    assert due_date((2025, 10), rfc(1)) == date(2025, 11, 19)
    assert due_date((2026, 7), rfc(7), {date(2026, 8, 18)}) == date(2026, 8, 24)


def test_statuses_cover_every_month_until_today():
    result = statuses((2026, 11), date(2027, 1, 25), {(2026, 11): date(2026, 12, 10)}, rfc(7))
    assert [s.period for s in result] == [(2026, 11), (2026, 12), (2027, 1)]
    filed, overdue, current = result
    assert filed.filed == date(2026, 12, 10)
    assert (overdue.filed, overdue.days_left) == (None, -3)
    assert current.days_left > 0
