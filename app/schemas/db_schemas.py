from pydantic import BaseModel, EmailStr
from typing import Optional
from datetime import datetime


class UserProfileBase(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str] = None
    user_type: str
    order_number: Optional[str] = None
    professional_order: Optional[str] = None
    activity_type: Optional[str] = None
    legal_form: Optional[str] = None
    wants_accountant_support: Optional[str] = "no"
    accountant_id: Optional[str] = None


class UserProfileCreate(UserProfileBase):
    id: Optional[str] = None


class UserProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    user_type: Optional[str] = None
    order_number: Optional[str] = None
    professional_order: Optional[str] = None
    activity_type: Optional[str] = None
    legal_form: Optional[str] = None
    wants_accountant_support: Optional[str] = None
    accountant_id: Optional[str] = None


class UserProfileRead(UserProfileBase):
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class CompanyBase(BaseModel):
    user_profile_id: str
    company_name: str
    legal_form: str
    company_type: str
    rccm: str
    nif: str
    employee_limit: int = 1
    status: str = "pending"


class CompanyCreate(CompanyBase):
    pass


class CompanyUpdate(BaseModel):
    company_name: Optional[str] = None
    legal_form: Optional[str] = None
    company_type: Optional[str] = None
    rccm: Optional[str] = None
    nif: Optional[str] = None
    employee_limit: Optional[int] = None
    status: Optional[str] = None


class CompanyRead(CompanyBase):
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class AccountingFirmBase(BaseModel):
    user_profile_id: str
    firm_name: str
    legal_form: str
    rccm: str
    nif: str
    order_number: str
    professional_order: str
    authorization_file_path: str
    status: str = "pending"


class AccountingFirmCreate(AccountingFirmBase):
    pass


class AccountingFirmUpdate(BaseModel):
    firm_name: Optional[str] = None
    legal_form: Optional[str] = None
    rccm: Optional[str] = None
    nif: Optional[str] = None
    order_number: Optional[str] = None
    professional_order: Optional[str] = None
    authorization_file_path: Optional[str] = None
    status: Optional[str] = None


class SupportingDocumentBase(BaseModel):
    company_id: str
    uploaded_by: str
    file_path: str
    file_name: str
    document_type: str  # facture, fiche_paie, recu, autre
    status: str = "uploaded"  # uploaded, journalized, invalid, authorization_requested
    ai_metadata: Optional[dict] = None
    invoice_number: Optional[str] = None
    has_qr_code: bool = False
    validation_error_message: Optional[str] = None


class SupportingDocumentCreate(SupportingDocumentBase):
    pass


class SupportingDocumentRead(SupportingDocumentBase):
    id: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class AccountingFirmRead(AccountingFirmBase):
    id: str
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None