"""Pure RESICO tax rules. No I/O.

Rates change with the law: check them against the current LISR and LIVA.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

IVA_RATE = Decimal("0.16")
CENT = Decimal("0.01")
ZERO = Decimal("0.00")

# Art. 113-E LISR, monthly income: (upper limit, rate). Not marginal.
ISR_BRACKETS = (
    (Decimal("25000"), Decimal("0.010")),
    (Decimal("50000"), Decimal("0.011")),
    (Decimal("83333.33"), Decimal("0.015")),
    (Decimal("208333.33"), Decimal("0.020")),
    (Decimal("3500000"), Decimal("0.025")),
)


def cents(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def isr_rate(month_income: Decimal) -> Decimal:
    for limit, rate in ISR_BRACKETS:
        if month_income <= limit:
            return rate
    raise ValueError(
        f"El ingreso mensual supera el límite de RESICO ({ISR_BRACKETS[-1][0]:,})."
    )


@dataclass(frozen=True)
class Calculation:
    subtotal: Decimal
    accumulated: Decimal
    month_income: Decimal
    rate: Decimal
    iva: Decimal
    isr: Decimal
    isr_retained: Decimal
    iva_retained: Decimal
    total_to_charge: Decimal
    isr_to_pay: Decimal
    isr_surplus: Decimal
    iva_to_pay: Decimal
    set_aside: Decimal
    net: Decimal


def calculate(
    subtotal: Decimal,
    accumulated: Decimal,
    isr_retention_rate: Decimal = Decimal("0"),
    iva_retention_rate: Decimal = Decimal("0"),
) -> Calculation:
    """Estimate the effect of one new invoice on top of the month's income."""
    month_income = accumulated + subtotal
    rate = isr_rate(month_income)
    # The bracket rate covers the whole month, so a new invoice also pays for
    # any rate increase on the income already accumulated.
    previous = cents(accumulated * isr_rate(accumulated))
    isr = cents(month_income * rate) - previous

    iva = cents(subtotal * IVA_RATE)
    isr_retained = cents(subtotal * isr_retention_rate)
    iva_retained = cents(subtotal * iva_retention_rate)
    total_to_charge = subtotal + iva - isr_retained - iva_retained

    # ISR and IVA are separate taxes: an ISR surplus does not offset IVA.
    isr_to_pay = max(isr - isr_retained, ZERO)
    isr_surplus = max(isr_retained - isr, ZERO)
    iva_to_pay = iva - iva_retained
    set_aside = isr_to_pay + iva_to_pay

    return Calculation(
        subtotal=subtotal,
        accumulated=accumulated,
        month_income=month_income,
        rate=rate,
        iva=iva,
        isr=isr,
        isr_retained=isr_retained,
        iva_retained=iva_retained,
        total_to_charge=total_to_charge,
        isr_to_pay=isr_to_pay,
        isr_surplus=isr_surplus,
        iva_to_pay=iva_to_pay,
        set_aside=set_aside,
        net=total_to_charge - set_aside,
    )


@dataclass(frozen=True)
class MonthSummary:
    income: Decimal
    iva: Decimal
    rate: Decimal
    isr: Decimal
    isr_retained: Decimal
    iva_retained: Decimal
    isr_to_pay: Decimal
    isr_surplus: Decimal
    iva_to_pay: Decimal
    iva_surplus: Decimal


def summarize(
    income: Decimal, iva: Decimal, isr_retained: Decimal, iva_retained: Decimal
) -> MonthSummary:
    """Estimate a month from collected amounts. Creditable IVA is not considered."""
    # Refunds can make a month negative; taxes are never estimated below zero.
    base = max(income, ZERO)
    tax_iva = max(iva, ZERO)
    isr_withheld = max(isr_retained, ZERO)
    iva_withheld = max(iva_retained, ZERO)
    rate = isr_rate(base)
    isr = cents(base * rate)
    return MonthSummary(
        income=income,
        iva=iva,
        rate=rate,
        isr=isr,
        isr_retained=isr_retained,
        iva_retained=iva_retained,
        isr_to_pay=max(isr - isr_withheld, ZERO),
        isr_surplus=max(isr_withheld - isr, ZERO),
        iva_to_pay=max(tax_iva - iva_withheld, ZERO),
        iva_surplus=max(iva_withheld - tax_iva, ZERO),
    )
