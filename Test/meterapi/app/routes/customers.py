from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Customer
from app.plans import PLANS
from app.schemas import ApiKeyOut, CustomerCreate, CustomerOut, InvoiceOut
from app.services.apikey_service import create_api_key
from app.services.billing_service import compute_invoice

router = APIRouter(prefix="/customers", tags=["customers"])


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    if payload.plan not in PLANS:
        raise HTTPException(status_code=422, detail=f"unknown plan: {payload.plan}")
    existing = db.query(Customer).filter(Customer.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=409, detail="email already registered")
    customer = Customer(name=payload.name, email=payload.email, plan=payload.plan)
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


def _get_customer(db: Session, customer_id: int) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="customer not found")
    return customer


@router.post("/{customer_id}/keys", response_model=ApiKeyOut, status_code=201)
def issue_key(customer_id: int, db: Session = Depends(get_db)):
    customer = _get_customer(db, customer_id)
    api_key, plaintext = create_api_key(db, customer)
    return ApiKeyOut(id=api_key.id, prefix=api_key.prefix, key=plaintext)


@router.get("/{customer_id}/invoice", response_model=InvoiceOut)
def get_invoice(customer_id: int, year: int, month: int, db: Session = Depends(get_db)):
    customer = _get_customer(db, customer_id)
    if not 1 <= month <= 12:
        raise HTTPException(status_code=422, detail="month must be 1-12")
    return compute_invoice(db, customer, year, month)
