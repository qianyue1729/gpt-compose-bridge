from pydantic import BaseModel


class CustomerCreate(BaseModel):
    name: str
    email: str
    plan: str = "free"


class CustomerOut(BaseModel):
    id: int
    name: str
    email: str
    plan: str

    model_config = {"from_attributes": True}


class ApiKeyOut(BaseModel):
    """Returned once at creation time; `key` is the plaintext secret."""

    id: int
    prefix: str
    key: str


class InvoiceOut(BaseModel):
    customer_id: int
    year: int
    month: int
    plan: str
    base_cents: int
    included_calls: int
    used_calls: int
    overage_calls: int
    overage_cents: int
    total_cents: int
