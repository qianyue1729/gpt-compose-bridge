from fastapi import APIRouter, Depends

from app.deps import require_api_key
from app.models import ApiKey

router = APIRouter(prefix="/v1", tags=["data"])

# The "product": a paid FX-rate endpoint. Rates are static so tests are
# deterministic; the value being sold here is the metered access itself.
FX_RATES = {
    "USD": 1.0,
    "EUR": 0.91,
    "JPY": 157.2,
    "GBP": 0.78,
    "CNY": 7.24,
}


@router.get("/fx")
def get_fx_rates(api_key: ApiKey = Depends(require_api_key)):
    return {"base": "USD", "rates": FX_RATES}
