"""
PGteria API v1 Domain Endpoints
"""
from __future__ import annotations

import re
import sqlite3
import uuid
from datetime import date, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status

from app.core.config import get_settings
from app.core.security import TokenError, create_jwt_token, decode_jwt_token
from app.schemas.api_schemas import (
    AdmissionCreateRequest,
    AnnouncementCreateRequest,
    BedCreateRequest,
    BedStatusUpdateRequest,
    BuildingCreateRequest,
    CheckoutRequest,
    ComplaintCreateRequest,
    ComplaintUpdateRequest,
    FloorCreateRequest,
    FoodMenuCreateRequest,
    FoodMenuUpdateRequest,
    LoginRequest,
    ObligationCreateRequest,
    PaymentCreateRequest,
    PaymentReverseRequest,
    PropertyCreateRequest,
    PropertyUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    RoomCreateRequest,
    StaffMemberCreateRequest,
    TenantCreateRequest,
    TenantUpdateRequest,
)
from app.services.domain_engine import (
    ActorContext,
    AuthenticationError,
    BedUnavailableError,
    CrossOrganizationAccessError,
    DuplicateIdempotencyError,
    ImmutableFinancialRecordError,
    PGteriaDomainError,
    PGteriaServiceEngine,
    PermissionDeniedError,
    ValidationError,
)

api_v1_router = APIRouter()
_settings = get_settings()
engine = PGteriaServiceEngine(_settings.SQLITE_DB_PATH)


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, AuthenticationError):
        return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
    if isinstance(exc, (PermissionDeniedError, CrossOrganizationAccessError)):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, (BedUnavailableError, DuplicateIdempotencyError, ImmutableFinancialRecordError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, ValidationError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, sqlite3.IntegrityError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Constraint conflict: {exc}")
    if isinstance(exc, PGteriaDomainError):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or f"pg-{uuid.uuid4().hex[:6]}"


def _issue_session_payload(user_id: str, org_id: str, role: str) -> Dict[str, Any]:
    profile = engine.get_actor_profile(user_id, org_id)
    access = create_jwt_token(user_id, org_id, role, token_type="access")
    refresh = create_jwt_token(user_id, org_id, role, token_type="refresh")
    return {
        "access_token": access["token"],
        "refresh_token": refresh["token"],
        "token_type": "bearer",
        "expires_at": access["exp"],
        "user": profile["user"],
        "organization": profile["organization"],
        "role": profile["role"],
        "scoped_property_ids": profile["scoped_property_ids"],
        "permissions": profile["permissions"],
    }


def get_auth_context(
    authorization: Optional[str] = Header(default=None),
    x_organization_id: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer access token.")
    token = authorization.split(" ", 1)[1].strip()
    try:
        payload = decode_jwt_token(token, expected_type="access")
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))

    if engine.is_token_revoked(payload["jti"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token has been revoked.")

    org_id = x_organization_id or payload["org_id"]
    try:
        profile = engine.get_actor_profile(payload["sub"], org_id)
        profile["token_jti"] = payload["jti"]
        profile["token_exp"] = payload["exp"]
        return profile
    except PGteriaDomainError as exc:
        raise _handle_domain_error(exc)


def get_actor(ctx: Dict[str, Any] = Depends(get_auth_context)) -> ActorContext:
    return ctx["actor"]


# --- Auth & Organization Endpoints ---
@api_v1_router.post("/auth/register", status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register_owner(payload: RegisterRequest):
    try:
        slug = payload.slug or f"{_slugify(payload.org_name)}-{uuid.uuid4().hex[:4]}"
        actor = engine.register_owner_and_organization(
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            password=payload.password,
            org_name=payload.org_name,
            slug=slug,
            city=payload.city,
        )
        return _issue_session_payload(actor.user_id, actor.organization_id, actor.role)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/auth/login", tags=["Auth"])
def login(payload: LoginRequest):
    try:
        auth = engine.authenticate_user(payload.email, payload.password)
        primary = auth["memberships"][0]
        session = _issue_session_payload(auth["user"]["id"], primary["organization_id"], primary["role"])
        session["memberships"] = auth["memberships"]
        return session
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/auth/demo", tags=["Auth"])
def login_or_bootstrap_demo():
    """Creates (idempotently) and signs into a ready-to-explore Pune PG demo workspace."""
    demo_email = "owner@sunrisepg.in"
    demo_password = "DemoPassword!2026"
    try:
        auth = engine.authenticate_user(demo_email, demo_password)
        primary = auth["memberships"][0]
        return _issue_session_payload(auth["user"]["id"], primary["organization_id"], primary["role"])
    except AuthenticationError:
        pass

    try:
        owner = engine.register_owner_and_organization(
            full_name="Aryan Pardeshi",
            email=demo_email,
            phone="+919822001100",
            password=demo_password,
            org_name="Sunrise PG Group",
            slug=f"sunrise-pg-pune-{uuid.uuid4().hex[:4]}",
            city="Pune",
        )
        prop1 = engine.create_property(owner, "SR-KOT", "Sunrise PG Kothrud", "Plot 14, Paud Road", "Kothrud", "MALE_ONLY")
        prop2 = engine.create_property(owner, "SR-HIN", "Sunrise Executive Hinjewadi", "Phase 1, Rajiv Gandhi IT Park", "Hinjewadi", "CO_ED")

        b1 = engine.create_building(owner, prop1, "BLD-A", "Wing A")
        f1 = engine.create_floor(owner, b1, 1, "First Floor")
        f2 = engine.create_floor(owner, b1, 2, "Second Floor")
        r101 = engine.create_room(owner, f1, "101", "TRIPLE", 3, "8500.00", "15000.00", "MALE_ONLY", ["WiFi", "Attached Bath", "Cupboard"])
        r102 = engine.create_room(owner, f1, "102", "DOUBLE", 2, "10500.00", "20000.00", "MALE_ONLY", ["WiFi", "AC", "Balcony"])
        r201 = engine.create_room(owner, f2, "201", "SINGLE", 1, "14000.00", "25000.00", "MALE_ONLY", ["WiFi", "AC", "Study Desk"])

        bed1 = engine.create_bed(owner, r101, "Bed A", "AVAILABLE")
        bed2 = engine.create_bed(owner, r101, "Bed B", "AVAILABLE")
        engine.create_bed(owner, r101, "Bed C", "MAINTENANCE")
        bed3 = engine.create_bed(owner, r102, "Bed A", "AVAILABLE")
        engine.create_bed(owner, r102, "Bed B", "AVAILABLE")
        engine.create_bed(owner, r201, "Bed A", "AVAILABLE")

        b2 = engine.create_building(owner, prop2, "TOWER-1", "Tower 1")
        f2_1 = engine.create_floor(owner, b2, 1, "Floor 1")
        r_h1 = engine.create_room(owner, f2_1, "H-101", "DOUBLE", 2, "11500.00", "22000.00", "CO_ED", ["WiFi", "AC", "Housekeeping"])
        bed_h1 = engine.create_bed(owner, r_h1, "Bed 1", "AVAILABLE")
        engine.create_bed(owner, r_h1, "Bed 2", "AVAILABLE")

        today_str = date.today().isoformat()
        t1 = engine.create_tenant(owner, "Rohan Kulkarni", "+919000011111", "MALE", "College Road, Nashik", "Suresh Kulkarni", "+919000011112", "AADHAAR", "XXXX-XXXX-1234", "rohan@example.in")
        t2 = engine.create_tenant(owner, "Aditya Joshi", "+919000022222", "MALE", "Rajarampuri, Kolhapur", "Prakash Joshi", "+919000022223", "AADHAAR", "XXXX-XXXX-5678", "aditya@example.in")
        t3 = engine.create_tenant(owner, "Sneha Deshmukh", "+919000033333", "FEMALE", "Shivaji Nagar, Satara", "Meera Deshmukh", "+919000033334", "PAN", "ABCDE1234F", "sneha@example.in")
        engine.create_tenant(owner, "Vikram Patil", "+919000044444", "MALE", "CIDCO, Aurangabad", "Sanjay Patil", "+919000044445", "DRIVING_LICENSE", "MH20-2021-8891", "vikram@example.in")

        adm1 = engine.admit_tenant(owner, t1, bed1, today_str, "8500.00", "15000.00", str(uuid.uuid4()))
        adm2 = engine.admit_tenant(owner, t2, bed3, today_str, "10500.00", "20000.00", str(uuid.uuid4()))
        adm3 = engine.admit_tenant(owner, t3, bed_h1, today_str, "11500.00", "22000.00", str(uuid.uuid4()))

        engine.record_payment(owner, adm1["tenancy_id"], "15000.00", today_str, "UPI", "SECURITY_DEPOSIT", str(uuid.uuid4()), reference_number="UPI-DEP-1001")
        engine.record_payment(
            owner,
            adm1["tenancy_id"],
            "5000.00",
            today_str,
            "CASH",
            "RENT",
            str(uuid.uuid4()),
            allocations=[{"obligation_id": adm1["rent_obligation_id"], "amount": "5000.00"}],
            notes="Partial rent received at admission",
        )
        engine.record_payment(owner, adm2["tenancy_id"], "20000.00", today_str, "BANK_TRANSFER", "SECURITY_DEPOSIT", str(uuid.uuid4()), reference_number="NEFT-2002")
        engine.record_payment(
            owner,
            adm2["tenancy_id"],
            "10500.00",
            today_str,
            "UPI",
            "RENT",
            str(uuid.uuid4()),
            allocations=[{"obligation_id": adm2["rent_obligation_id"], "amount": "10500.00"}],
            reference_number="UPI-RNT-2003",
        )
        engine.record_payment(owner, adm3["tenancy_id"], "22000.00", today_str, "UPI", "SECURITY_DEPOSIT", str(uuid.uuid4()), reference_number="UPI-DEP-3001")

        engine.add_staff_member(owner, "Mahesh Shinde", "mahesh@sunrisepg.in", "+919822003300", "StaffPass!2026", "PROPERTY_MANAGER", scoped_property_ids=[prop1])
        engine.add_staff_member(owner, "Priya Gokhale", "priya@sunrisepg.in", "+919822004400", "AccPass!2026", "ACCOUNTANT")

        engine.publish_food_menu(owner, prop1, today_str, "BREAKFAST", "Kanda Poha, Masala Chai, Boiled Eggs / Banana")
        engine.publish_food_menu(owner, prop1, today_str, "LUNCH", "Chapati, Paneer Butter Masala, Jeera Rice, Dal Fry, Salad")
        engine.publish_food_menu(owner, prop1, today_str, "DINNER", "Bhakri / Chapati, Mix Veg, Dal Tadka, Steamed Rice, Gulab Jamun")

        engine.create_announcement(owner, prop1, "Scheduled Overhead Tank Cleaning", "Water supply will be paused between 2:00 PM and 4:00 PM this Sunday for routine tank sanitization.")
        engine.create_complaint(owner, prop1, r101, t1, "WIFI", "5GHz router signal drops intermittently near Bed A window.", "HIGH")
        engine.create_complaint(owner, prop2, r_h1, t3, "PLUMBING", "Bathroom tap washer needs replacement.", "MEDIUM")

        # Keep bed2 available for immediate admission demo
        _ = bed2
        return _issue_session_payload(owner.user_id, owner.organization_id, owner.role)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/auth/refresh", tags=["Auth"])
def refresh_token(payload: RefreshRequest):
    try:
        claims = decode_jwt_token(payload.refresh_token, expected_type="refresh")
        if engine.is_token_revoked(claims["jti"]):
            raise AuthenticationError("Refresh token has been revoked.")
        engine.revoke_token(claims["jti"], claims["exp"])
        return _issue_session_payload(claims["sub"], claims["org_id"], claims["role"])
    except TokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, tags=["Auth"])
def logout(ctx: Dict[str, Any] = Depends(get_auth_context)):
    engine.revoke_token(ctx["token_jti"], ctx["token_exp"])
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@api_v1_router.get("/auth/me", tags=["Auth"])
def auth_me(ctx: Dict[str, Any] = Depends(get_auth_context)):
    return {
        "user": ctx["user"],
        "organization": ctx["organization"],
        "role": ctx["role"],
        "scoped_property_ids": ctx["scoped_property_ids"],
        "permissions": ctx["permissions"],
    }


@api_v1_router.get("/organizations/members", tags=["Organization"])
def list_members(actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_org_members(actor)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/organizations/members", status_code=status.HTTP_201_CREATED, tags=["Organization"])
def add_member(payload: StaffMemberCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        member = engine.add_staff_member(
            actor=actor,
            full_name=payload.full_name,
            email=payload.email,
            phone=payload.phone,
            password=payload.password,
            role_code=payload.role_code,
            scoped_property_ids=payload.scoped_property_ids,
            custom_permissions=payload.custom_permissions,
        )
        return {"user_id": member.user_id, "role_code": member.role, "scoped_property_ids": member.scoped_property_ids}
    except Exception as exc:
        raise _handle_domain_error(exc)


# --- Property Hierarchy Endpoints ---
@api_v1_router.get("/properties", tags=["Properties"])
def list_properties(actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_properties(actor)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/properties", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_property(payload: PropertyCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        prop_id = engine.create_property(
            actor, payload.code, payload.name, payload.address_line, payload.locality, payload.gender_policy, payload.city
        )
        return engine.get_property_detail(actor, prop_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/properties/{property_id}", tags=["Properties"])
def get_property(property_id: str, include_hierarchy: bool = Query(default=True), actor: ActorContext = Depends(get_actor)):
    try:
        if include_hierarchy:
            return engine.get_property_hierarchy(actor, property_id)
        return engine.get_property_detail(actor, property_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.patch("/properties/{property_id}", tags=["Properties"])
def update_property(property_id: str, payload: PropertyUpdateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.update_property(
            actor,
            property_id,
            name=payload.name,
            address_line=payload.address_line,
            locality=payload.locality,
            city=payload.city,
            gender_policy=payload.gender_policy,
            status=payload.status,
        )
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.delete("/properties/{property_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Properties"])
def delete_property(property_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        engine.deactivate_property(actor, property_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/properties/{property_id}/buildings", tags=["Properties"])
def list_buildings(property_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_buildings(actor, property_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/properties/{property_id}/buildings", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_building(property_id: str, payload: BuildingCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        b_id = engine.create_building(actor, property_id, payload.code, payload.name)
        return {"id": b_id, "property_id": property_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/buildings/{building_id}/floors", tags=["Properties"])
def list_floors(building_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_floors(actor, building_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/buildings/{building_id}/floors", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_floor(building_id: str, payload: FloorCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        f_id = engine.create_floor(actor, building_id, payload.floor_number, payload.floor_name)
        return {"id": f_id, "building_id": building_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/floors/{floor_id}/rooms", tags=["Properties"])
def list_rooms(floor_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_rooms(actor, floor_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/floors/{floor_id}/rooms", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_room(floor_id: str, payload: RoomCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        r_id = engine.create_room(
            actor,
            floor_id,
            payload.room_number,
            payload.room_type,
            payload.target_capacity,
            payload.monthly_rent,
            payload.security_deposit,
            payload.gender_policy,
            payload.facilities,
        )
        return {"id": r_id, "floor_id": floor_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/rooms/{room_id}/beds", tags=["Properties"])
def list_beds(room_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_beds(actor, room_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/rooms/{room_id}/beds", status_code=status.HTTP_201_CREATED, tags=["Properties"])
def create_bed(room_id: str, payload: BedCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        bed_id = engine.create_bed(actor, room_id, payload.bed_label, payload.status)
        return {"id": bed_id, "room_id": room_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.patch("/beds/{bed_id}", tags=["Properties"])
def update_bed(bed_id: str, payload: BedStatusUpdateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        engine.update_bed_status(actor, bed_id, payload.status)
        return {"id": bed_id, "status": payload.status}
    except Exception as exc:
        raise _handle_domain_error(exc)


# --- Tenants, Admissions & Checkouts ---
@api_v1_router.get("/tenants", tags=["Tenants"])
def list_tenants(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    actor: ActorContext = Depends(get_actor),
):
    try:
        return {"items": engine.list_tenants(actor, status=status_filter, search=search)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/tenants", status_code=status.HTTP_201_CREATED, tags=["Tenants"])
def create_tenant(payload: TenantCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        tenant_id = engine.create_tenant(
            actor,
            payload.full_name,
            payload.phone,
            payload.gender,
            payload.permanent_address,
            payload.emergency_contact_name,
            payload.emergency_contact_phone,
            payload.kyc_document_type,
            payload.kyc_document_ref,
            payload.email,
        )
        return engine.get_tenant_detail(actor, tenant_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/tenants/{tenant_id}", tags=["Tenants"])
def get_tenant(tenant_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_tenant_detail(actor, tenant_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.patch("/tenants/{tenant_id}", tags=["Tenants"])
def update_tenant(tenant_id: str, payload: TenantUpdateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.update_tenant(
            actor,
            tenant_id,
            full_name=payload.full_name,
            phone=payload.phone,
            email=payload.email,
            permanent_address=payload.permanent_address,
            emergency_contact_name=payload.emergency_contact_name,
            emergency_contact_phone=payload.emergency_contact_phone,
        )
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/tenancies", tags=["Admissions"])
def list_tenancies(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    property_id: Optional[str] = Query(default=None),
    actor: ActorContext = Depends(get_actor),
):
    try:
        return {"items": engine.list_tenancies(actor, status=status_filter, property_id=property_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/admissions", tags=["Admissions"])
def list_admissions(property_id: Optional[str] = Query(default=None), actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_admissions(actor, property_id=property_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/admissions", status_code=status.HTTP_201_CREATED, tags=["Admissions"])
def admit_tenant(
    payload: AdmissionCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    actor: ActorContext = Depends(get_actor),
):
    try:
        idem = idempotency_key or str(uuid.uuid4())
        return engine.admit_tenant(
            actor,
            payload.tenant_id,
            payload.bed_id,
            payload.admission_date,
            payload.agreed_monthly_rent,
            payload.agreed_security_deposit,
            idem,
            payload.expected_checkout_date,
        )
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/tenancies/{tenancy_id}/checkout", tags=["Admissions"])
def checkout_tenancy(tenancy_id: str, payload: CheckoutRequest, actor: ActorContext = Depends(get_actor)):
    try:
        result = engine.checkout_tenancy(actor, tenancy_id, payload.checkout_date, payload.damage_deductions)
        return {
            "checkout_id": result["checkout_id"],
            "outstanding_rent_dues": str(result["outstanding_rent_dues"]),
            "damage_deductions": str(result["damage_deductions"]),
            "security_deposit_held": str(result["security_deposit_held"]),
            "refundable_deposit_amount": str(result["refundable_deposit_amount"]),
            "additional_payable_by_tenant": str(result["additional_payable_by_tenant"]),
        }
    except Exception as exc:
        raise _handle_domain_error(exc)


# --- Financial & Ledger Endpoints ---
@api_v1_router.get("/obligations", tags=["Finance"])
def list_obligations(
    tenancy_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    actor: ActorContext = Depends(get_actor),
):
    try:
        return {"items": engine.list_obligations(actor, tenancy_id=tenancy_id, status=status_filter)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/obligations", status_code=status.HTTP_201_CREATED, tags=["Finance"])
def create_obligation(payload: ObligationCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        ob_id = engine.create_rent_obligation(
            actor,
            payload.tenancy_id,
            payload.billing_period_start,
            payload.billing_period_end,
            payload.due_date,
            payload.amount_due,
            payload.category,
        )
        return {"id": ob_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/payments", tags=["Finance"])
def list_payments(tenancy_id: Optional[str] = Query(default=None), actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_payments(actor, tenancy_id=tenancy_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/payments", status_code=status.HTTP_201_CREATED, tags=["Finance"])
def record_payment(
    payload: PaymentCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    actor: ActorContext = Depends(get_actor),
):
    try:
        idem = idempotency_key or str(uuid.uuid4())
        allocations = [a.model_dump() for a in payload.allocations] if payload.allocations else None
        return engine.record_payment(
            actor,
            payload.tenancy_id,
            payload.amount,
            payload.payment_date,
            payload.payment_method,
            payload.payment_category,
            idem,
            allocations=allocations,
            reference_number=payload.reference_number,
            notes=payload.notes,
        )
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/payments/{payment_id}", tags=["Finance"])
def get_payment(payment_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_payment_detail(actor, payment_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/payments/{payment_id}/verify", tags=["Finance"])
def verify_payment(payment_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.verify_payment(actor, payment_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/payments/{payment_id}/reverse", tags=["Finance"])
def reverse_payment(payment_id: str, payload: PaymentReverseRequest, actor: ActorContext = Depends(get_actor)):
    try:
        adj_id = engine.reverse_payment_with_adjustment(actor, payment_id, payload.reason)
        return {"adjustment_id": adj_id, "payment_id": payment_id, "verification_status": "REVERSED"}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/tenants/{tenant_id}/ledger", tags=["Finance"])
def get_tenant_ledger(tenant_id: str, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_tenant_full_ledger(actor, tenant_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


# --- Operations & Analytics Endpoints ---
@api_v1_router.get("/food/menus", tags=["Operations"])
def list_food_menus(
    property_id: Optional[str] = Query(default=None),
    menu_date: Optional[str] = Query(default=None),
    actor: ActorContext = Depends(get_actor),
):
    try:
        return {"items": engine.list_food_menus(actor, property_id=property_id, menu_date=menu_date)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/food/menus", status_code=status.HTTP_201_CREATED, tags=["Operations"])
def publish_food_menu(payload: FoodMenuCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        menu_id = engine.publish_food_menu(
            actor, payload.property_id, payload.menu_date, payload.meal_type, payload.items_description
        )
        return {"id": menu_id, **payload.model_dump(), "is_published": True}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.patch("/food/menus/{menu_id}", tags=["Operations"])
def update_food_menu(menu_id: str, payload: FoodMenuUpdateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        return engine.update_food_menu(actor, menu_id, payload.items_description, payload.is_published)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/announcements", tags=["Operations"])
def list_announcements(property_id: Optional[str] = Query(default=None), actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_announcements(actor, property_id=property_id)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/announcements", status_code=status.HTTP_201_CREATED, tags=["Operations"])
def create_announcement(payload: AnnouncementCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        ann_id = engine.create_announcement(
            actor, payload.property_id, payload.title, payload.description, payload.expires_at
        )
        return {"id": ann_id, **payload.model_dump()}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/complaints", tags=["Operations"])
def list_complaints(
    property_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    actor: ActorContext = Depends(get_actor),
):
    try:
        return {"items": engine.list_complaints(actor, property_id=property_id, status=status_filter)}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.post("/complaints", status_code=status.HTTP_201_CREATED, tags=["Operations"])
def create_complaint(payload: ComplaintCreateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        c_id = engine.create_complaint(
            actor, payload.property_id, payload.room_id, payload.tenant_id, payload.category, payload.description, payload.priority
        )
        return {"id": c_id, **payload.model_dump(), "status": "OPEN"}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.patch("/complaints/{complaint_id}", tags=["Operations"])
def update_complaint(complaint_id: str, payload: ComplaintUpdateRequest, actor: ActorContext = Depends(get_actor)):
    try:
        engine.update_complaint_status(actor, complaint_id, payload.status, payload.resolution_notes)
        return {"id": complaint_id, "status": payload.status, "resolution_notes": payload.resolution_notes}
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/dashboard/overview", tags=["Analytics"])
def dashboard_overview(actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_dashboard_overview(actor)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/dashboard/financial-summary", tags=["Analytics"])
def dashboard_financial_summary(actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_financial_summary(actor)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/dashboard/occupancy-summary", tags=["Analytics"])
def dashboard_occupancy_summary(actor: ActorContext = Depends(get_actor)):
    try:
        return engine.get_occupancy_summary(actor)
    except Exception as exc:
        raise _handle_domain_error(exc)


@api_v1_router.get("/audit-logs", tags=["Security"])
def list_audit_logs(limit: int = Query(default=100, ge=1, le=500), actor: ActorContext = Depends(get_actor)):
    try:
        return {"items": engine.list_audit_logs(actor, limit=limit)}
    except Exception as exc:
        raise _handle_domain_error(exc)
