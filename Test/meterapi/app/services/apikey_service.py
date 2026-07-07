"""API key issuing and verification.

TODO(harness): implement both functions. Contract:

create_api_key(db, customer) -> tuple[ApiKey, str]
    - Generate a plaintext key: "mk_" + 32 hex chars (secrets.token_hex(16)).
    - Store only sha256(plaintext).hexdigest() in ApiKey.key_hash.
    - Store the first 10 chars of the plaintext in ApiKey.prefix.
    - Persist and return (api_key_row, plaintext).

verify_api_key(db, plaintext) -> ApiKey | None
    - Hash the plaintext and look up an ACTIVE ApiKey by key_hash.
    - Return None for unknown or inactive keys.
"""

from sqlalchemy.orm import Session

from app.models import ApiKey, Customer


def create_api_key(db: Session, customer: Customer) -> tuple[ApiKey, str]:
    raise NotImplementedError("create_api_key is not implemented yet")


def verify_api_key(db: Session, plaintext: str) -> ApiKey | None:
    raise NotImplementedError("verify_api_key is not implemented yet")
