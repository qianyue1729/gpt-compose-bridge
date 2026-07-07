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

from sqlalchemy.orm import Session

from app.models import ApiKey, UsageRecord


def record_usage(db: Session, api_key: ApiKey, endpoint: str) -> UsageRecord:
    raise NotImplementedError("record_usage is not implemented yet")


def check_quota(db: Session, api_key: ApiKey) -> bool:
    raise NotImplementedError("check_quota is not implemented yet")
