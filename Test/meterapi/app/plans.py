"""Pricing plans.

- base_cents: fixed monthly fee.
- included_calls: calls covered by the monthly fee.
- overage_cents_per_call: price for each call beyond included_calls.
  None means the plan has a hard limit: requests beyond the quota are
  rejected with HTTP 429 instead of being billed.
"""

PLANS: dict[str, dict] = {
    "free": {
        "base_cents": 0,
        "included_calls": 100,
        "overage_cents_per_call": None,
    },
    "pro": {
        "base_cents": 2900,
        "included_calls": 10_000,
        "overage_cents_per_call": 1,
    },
}
