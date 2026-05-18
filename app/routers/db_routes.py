from fastapi import APIRouter, HTTPException
from app.schemas.db_schemas import (
    UserProfileCreate, UserProfileUpdate,
    CompanyCreate, CompanyUpdate,
    AccountingFirmCreate, AccountingFirmUpdate
)
from app.services.db_service import DatabaseService

router = APIRouter(prefix="/api", tags=["Database"])


def _filter_payload(data):
    return {k: v for k, v in data.model_dump().items() if v is not None}


@router.get("/user-profiles")
def list_user_profiles():
    try:
        return DatabaseService.list_rows("user_profile")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/user-profiles/{row_id}")
def get_user_profile(row_id: str):
    try:
        return DatabaseService.get_row_by_id("user_profile", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/user-profiles")
def create_user_profile(data: UserProfileCreate):
    try:
        return DatabaseService.create_row("user_profile", data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/user-profiles/{row_id}")
def update_user_profile(row_id: str, data: UserProfileUpdate):
    try:
        return DatabaseService.update_row("user_profile", row_id, _filter_payload(data))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/user-profiles/{row_id}")
def delete_user_profile(row_id: str):
    try:
        return DatabaseService.delete_row("user_profile", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/companies")
def list_companies():
    try:
        return DatabaseService.list_rows("company")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/companies/{row_id}")
def get_company(row_id: str):
    try:
        return DatabaseService.get_row_by_id("company", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/companies")
def create_company(data: CompanyCreate):
    try:
        return DatabaseService.create_row("company", data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/companies/{row_id}")
def update_company(row_id: str, data: CompanyUpdate):
    try:
        return DatabaseService.update_row("company", row_id, _filter_payload(data))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/companies/{row_id}")
def delete_company(row_id: str):
    try:
        return DatabaseService.delete_row("company", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/accounting-firms")
def list_accounting_firms():
    try:
        return DatabaseService.list_rows("accounting_firm")
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/accounting-firms/{row_id}")
def get_accounting_firm(row_id: str):
    try:
        return DatabaseService.get_row_by_id("accounting_firm", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/accounting-firms")
def create_accounting_firm(data: AccountingFirmCreate):
    try:
        return DatabaseService.create_row("accounting_firm", data.model_dump())
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/accounting-firms/{row_id}")
def update_accounting_firm(row_id: str, data: AccountingFirmUpdate):
    try:
        return DatabaseService.update_row("accounting_firm", row_id, _filter_payload(data))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/accounting-firms/{row_id}")
def delete_accounting_firm(row_id: str):
    try:
        return DatabaseService.delete_row("accounting_firm", row_id)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))