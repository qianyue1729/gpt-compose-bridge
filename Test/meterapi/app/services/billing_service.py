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

from sqlalchemy.orm import Session

from app.models import Customer


def compute_invoice(db: Session, customer: Customer, year: int, month: int) -> dict:
    raise NotImplementedError("compute_invoice is not implemented yet")
