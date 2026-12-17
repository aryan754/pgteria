"""
PGteria Pydantic v2 Request Schemas
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=255)
    phone: str = Field(..., min_length=10, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    org_name: str = Field(..., min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=100)
    city: str = Field(default="Pune", max_length=80)


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class StaffMemberCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    email: str = Field(..., min_length=5, max_length=255)
    phone: str = Field(..., min_length=10, max_length=20)
    password: str = Field(..., min_length=8, max_length=128)
    role_code: str = Field(..., pattern="^(PROPERTY_MANAGER|STAFF|ACCOUNTANT)$")
    scoped_property_ids: List[str] = Field(default_factory=list)
    custom_permissions: List[str] = Field(default_factory=list)


class PropertyCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=3, max_length=160)
    address_line: str = Field(..., min_length=3)
    locality: str = Field(..., min_length=2, max_length=100)
    city: str = "Pune"
    gender_policy: str = Field(default="MALE_ONLY", pattern="^(MALE_ONLY|FEMALE_ONLY|CO_ED)$")


class PropertyUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=160)
    address_line: Optional[str] = None
    locality: Optional[str] = None
    city: Optional[str] = None
    gender_policy: Optional[str] = Field(default=None, pattern="^(MALE_ONLY|FEMALE_ONLY|CO_ED)$")
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|INACTIVE|UNDER_RENOVATION)$")


class BuildingCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)


class FloorCreateRequest(BaseModel):
    floor_number: int
    floor_name: str = Field(..., min_length=1, max_length=80)


class RoomCreateRequest(BaseModel):
    room_number: str = Field(..., min_length=1, max_length=32)
    room_type: str = Field(..., pattern="^(SINGLE|DOUBLE|TRIPLE|FOUR_SHARING|CUSTOM)$")
    target_capacity: int = Field(..., ge=1, le=20)
    monthly_rent: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    security_deposit: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    gender_policy: str = Field(default="MALE_ONLY", pattern="^(MALE_ONLY|FEMALE_ONLY|CO_ED)$")
    facilities: List[str] = Field(default_factory=list)


class BedCreateRequest(BaseModel):
    bed_label: str = Field(..., min_length=1, max_length=32)
    status: str = Field(default="AVAILABLE", pattern="^(AVAILABLE|RESERVED|MAINTENANCE|INACTIVE)$")


class BedStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(AVAILABLE|RESERVED|MAINTENANCE|INACTIVE)$")


class TenantCreateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=160)
    phone: str = Field(..., min_length=10, max_length=20)
    email: Optional[str] = None
    gender: str = Field(..., pattern="^(MALE|FEMALE|OTHER)$")
    permanent_address: str = Field(..., min_length=5)
    emergency_contact_name: str = Field(..., min_length=2)
    emergency_contact_phone: str = Field(..., min_length=10)
    kyc_document_type: str = Field(..., pattern="^(AADHAAR|PAN|PASSPORT|DRIVING_LICENSE)$")
    kyc_document_ref: str = Field(..., min_length=4, max_length=64)


class TenantUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    permanent_address: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None


class AdmissionCreateRequest(BaseModel):
    tenant_id: str
    bed_id: str
    admission_date: str
    agreed_monthly_rent: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    agreed_security_deposit: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    expected_checkout_date: Optional[str] = None


class CheckoutRequest(BaseModel):
    checkout_date: str
    damage_deductions: str = Field(default="0.00", pattern=r"^\d+(\.\d{1,2})?$")


class ObligationCreateRequest(BaseModel):
    tenancy_id: str
    billing_period_start: str
    billing_period_end: str
    due_date: str
    amount_due: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    category: str = Field(default="RENT", pattern="^(RENT|MAINTENANCE|ELECTRICITY|LATE_FEE|OTHER)$")


class PaymentAllocationItem(BaseModel):
    obligation_id: str
    amount: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")


class PaymentCreateRequest(BaseModel):
    tenancy_id: str
    amount: str = Field(..., pattern=r"^\d+(\.\d{1,2})?$")
    payment_date: str
    payment_method: str = Field(..., pattern="^(CASH|UPI|BANK_TRANSFER|OTHER)$")
    payment_category: str = Field(..., pattern="^(RENT|SECURITY_DEPOSIT|MISCELLANEOUS)$")
    allocations: Optional[List[PaymentAllocationItem]] = None
    reference_number: Optional[str] = None
    notes: Optional[str] = None


class PaymentReverseRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=500)


class FoodMenuCreateRequest(BaseModel):
    property_id: str
    menu_date: str
    meal_type: str = Field(..., pattern="^(BREAKFAST|LUNCH|SNACKS|DINNER)$")
    items_description: str = Field(..., min_length=2)


class FoodMenuUpdateRequest(BaseModel):
    items_description: str = Field(..., min_length=2)
    is_published: bool = True


class AnnouncementCreateRequest(BaseModel):
    property_id: str
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=3)
    expires_at: Optional[str] = None


class ComplaintCreateRequest(BaseModel):
    property_id: str
    room_id: str
    tenant_id: str
    category: str = Field(..., pattern="^(PLUMBING|ELECTRICAL|CLEANING|FOOD|WIFI|FURNITURE|SECURITY|OTHER)$")
    description: str = Field(..., min_length=4)
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|URGENT)$")


class ComplaintUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(OPEN|ASSIGNED|IN_PROGRESS|RESOLVED|CLOSED)$")
    resolution_notes: Optional[str] = None
