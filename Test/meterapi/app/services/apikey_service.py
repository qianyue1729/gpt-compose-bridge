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

import hashlib
import secrets

from sqlalchemy.orm import Session

from app.models import ApiKey, Customer


def create_api_key(db: Session, customer: Customer) -> tuple[ApiKey, str]:
    plaintext = "mk_" + secrets.token_hex(16)
    api_key = ApiKey(
        customer_id=customer.id,
        key_hash=hashlib.sha256(plaintext.encode()).hexdigest(),
        prefix=plaintext[:10],
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    return api_key, plaintext


def verify_api_key(db: Session, plaintext: str) -> ApiKey | None:
    key_hash = hashlib.sha256(plaintext.encode()).hexdigest()
    return (
        db.query(ApiKey)
        .filter(ApiKey.key_hash == key_hash, ApiKey.active.is_(True))
        .first()
    )
