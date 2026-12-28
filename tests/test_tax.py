from decimal import Decimal as D

import pytest

from ajolote.tax import calculate, isr_rate, summarize


@pytest.mark.parametrize(
    "income, rate",
    [
        ("0.01", "0.010"),
        ("25000", "0.010"),
        ("25000.01", "0.011"),
        ("50000", "0.011"),
        ("50000.01", "0.015"),
        ("83333.33", "0.015"),
        ("83333.34", "0.020"),
        ("170000", "0.020"),
        ("208333.33", "0.020"),
        ("208333.34", "0.025"),
        ("3500000", "0.025"),
    ],
)
def test_isr_rate_brackets(income, rate):
    assert isr_rate(D(income)) == D(rate)


def test_isr_rate_rejects_income_above_resico_limit():
    with pytest.raises(ValueError):
        isr_rate(D("3500000.01"))


def test_calculation_without_retentions():
    r = calculate(D("10000"), D("0"))
    assert (r.iva, r.isr, r.total_to_charge) == (D("1600.00"), D("100.00"), D("11600.00"))
    assert (r.set_aside, r.net) == (D("1700.00"), D("9900.00"))


def test_rate_applies_to_the_whole_month():
    r = calculate(D("5000"), D("22000"))
    # 27,000 * 1.1% - 22,000 * 1.0%
    assert r.rate == D("0.011")
    assert r.isr == D("77.00")


def test_client_retentions_reduce_charge_and_set_aside():
    r = calculate(D("10000"), D("30000"), D("0.0125"), D("0.106667"))
    assert (r.isr_retained, r.iva_retained) == (D("125.00"), D("1066.67"))
    assert r.total_to_charge == D("10408.33")
    # ISR: 40,000 * 1.1% - 30,000 * 1.1% = 110; retained 125
    assert (r.isr_to_pay, r.isr_surplus) == (D("0.00"), D("15.00"))
    assert r.iva_to_pay == D("533.33")
    assert r.set_aside == D("533.33")
    assert r.net == D("9875.00")


def test_rounding_is_half_up_to_cents():
    assert calculate(D("0.50") + D("0.03125"), D("0")).iva == D("0.09")
    assert calculate(D("100.50"), D("0")).isr == D("1.01")


def test_month_summary_applies_retentions_per_tax():
    s = summarize(D("30000"), D("4800"), D("375"), D("3200.01"))
    assert (s.rate, s.isr) == (D("0.011"), D("330.00"))
    assert (s.isr_to_pay, s.isr_surplus) == (D("0.00"), D("45.00"))
    assert s.iva_to_pay == D("1599.99")


def test_month_summary_without_income():
    s = summarize(D("0"), D("0"), D("0"), D("0"))
    assert (s.isr, s.isr_to_pay, s.iva_to_pay) == (D("0"), D("0"), D("0"))
