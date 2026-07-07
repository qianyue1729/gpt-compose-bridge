from fastapi import Depends, Header, HTTPException

from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApiKey
from app.services.apikey_service import verify_api_key
from app.services.metering_service import check_quota, record_usage


def require_api_key(
    x_api_key: str = Header(default=""),
    db: Session = Depends(get_db),
) -> ApiKey:
    """Authenticate, enforce quota, and meter the call - in that order."""
    if not x_api_key:
        raise HTTPException(status_code=401, detail="missing X-API-Key header")
    api_key = verify_api_key(db, x_api_key)
    if api_key is None:
        raise HTTPException(status_code=401, detail="invalid or inactive API key")
    if not check_quota(db, api_key):
        raise HTTPException(status_code=429, detail="monthly quota exceeded")
    record_usage(db, api_key, endpoint="/v1/fx")
    return api_key
