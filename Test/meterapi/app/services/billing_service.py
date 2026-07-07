"""Monthly invoice computation.

TODO(harness): implement. Contract:

compute_invoice(db, customer, year, month) -> dict
    - Count the customer's UsageRecords whose timestamp falls inside the
      given calendar month (UTC).
    - Read the plan from app.plans.PLANS (customer.plan).
    - overage_calls = max(0, used_calls - included_calls); for hard-limit
      plans (overage_cents_per_call is None) overage is always 0 cents.
    - total_cents = base_cents + overage_cents.
    - Return a dict with exactly these keys:
      customer_id, year, month, plan, base_cents, included_calls,
      used_calls, overage_calls, overage_cents, total_cents.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Customer, UsageRecord
from app.plans import PLANS


def _month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)
    return start, end


def compute_invoice(db: Session, customer: Customer, year: int, month: int) -> dict:
    start, end = _month_bounds(year, month)
    used_calls = (
        db.query(UsageRecord)
        .filter(
            UsageRecord.customer_id == customer.id,
            UsageRecord.timestamp >= start,
            UsageRecord.timestamp < end,
        )
        .count()
    )

    plan = PLANS[customer.plan]
    included_calls = plan["included_calls"]
    overage_calls = max(0, used_calls - included_calls)
    rate = plan["overage_cents_per_call"]
    overage_cents = 0 if rate is None else overage_calls * rate
    base_cents = plan["base_cents"]

    return {
        "customer_id": customer.id,
        "year": year,
        "month": month,
        "plan": customer.plan,
        "base_cents": base_cents,
        "included_calls": included_calls,
        "used_calls": used_calls,
        "overage_calls": overage_calls,
        "overage_cents": overage_cents,
        "total_cents": base_cents + overage_cents,
    }
