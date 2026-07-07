"""Usage metering and quota enforcement.

TODO(harness): implement both functions. Contract:

record_usage(db, api_key, endpoint) -> UsageRecord
    - Insert a UsageRecord for this api_key/customer/endpoint (timestamp now).
    - Persist and return it.

check_quota(db, api_key) -> bool
    - Count this CUSTOMER's usage records in the current calendar month
      (UTC; all keys of the customer count toward the same quota).
    - Look up the customer's plan in app.plans.PLANS.
    - If the plan has overage_cents_per_call = None (hard limit):
      return True only while used < included_calls.
    - Plans with overage pricing are never blocked: always return True.
"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import ApiKey, UsageRecord
from app.plans import PLANS


def _month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1)
    if month == 12:
        end = datetime(year + 1, 1, 1)
    else:
        end = datetime(year, month + 1, 1)
    return start, end


def record_usage(db: Session, api_key: ApiKey, endpoint: str) -> UsageRecord:
    record = UsageRecord(
        api_key_id=api_key.id,
        customer_id=api_key.customer_id,
        endpoint=endpoint,
        timestamp=datetime.utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def check_quota(db: Session, api_key: ApiKey) -> bool:
    plan = PLANS[api_key.customer.plan]
    if plan["overage_cents_per_call"] is not None:
        return True

    now = datetime.utcnow()
    start, end = _month_bounds(now.year, now.month)
    used = (
        db.query(UsageRecord)
        .filter(
            UsageRecord.customer_id == api_key.customer_id,
            UsageRecord.timestamp >= start,
            UsageRecord.timestamp < end,
        )
        .count()
    )
    return used < plan["included_calls"]
