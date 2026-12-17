"""
PGteria Transactional Domain Engine
Implements all 7 Phases of Business Logic with ACID SQLite/PostgreSQL transactions,
Row-Level Organization Isolation, RBAC enforcement, Pessimistic Bed Allocation,
and NUMERIC(12,2) Decimal Financial Ledger.
"""
from __future__ import annotations
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional


def to_inr(val: Any) -> Decimal:
    if isinstance(val, float):
        raise ValueError("Floating-point monetary values are strictly prohibited; pass Decimal or str.")
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class PGteriaDomainError(Exception):
    pass


class AuthenticationError(PGteriaDomainError):
    pass


class PermissionDeniedError(PGteriaDomainError):
    pass


class CrossOrganizationAccessError(PGteriaDomainError):
    pass


class BedUnavailableError(PGteriaDomainError):
    pass


class ImmutableFinancialRecordError(PGteriaDomainError):
    pass


class DuplicateIdempotencyError(PGteriaDomainError):
    pass


class ValidationError(PGteriaDomainError):
    pass


ROLE_PERMISSIONS: Dict[str, set[str]] = {
    "OWNER": {
        "org:manage", "staff:manage", "property:create", "property:write", "property:read",
        "property:deactivate", "hierarchy:manage", "tenant:write", "tenant:read",
        "admission:execute", "checkout:execute", "payment:record", "payment:verify",
        "adjustment:create", "food:manage", "announcement:manage", "complaint:create",
        "complaint:update", "reports:financial", "reports:occupancy",
    },
    "PROPERTY_MANAGER": {
        "property:read", "hierarchy:manage", "tenant:write", "tenant:read",
        "admission:execute", "checkout:execute", "food:manage", "announcement:manage",
        "complaint:create", "complaint:update", "reports:occupancy",
    },
    "STAFF": {
        "property:read", "tenant:read", "food:manage", "complaint:update",
    },
    "ACCOUNTANT": {
        "property:read", "tenant:read", "payment:record", "payment:verify",
        "adjustment:create", "reports:financial",
    },
}


@dataclass(frozen=True)
class ActorContext:
    user_id: str
    organization_id: str
    role: str
    scoped_property_ids: Optional[List[str]] = None
    custom_permissions: Optional[List[str]] = None


class PGteriaServiceEngine:
    """
    Production-grade transactional service layer implementing all 27 domain entities
    and enforcing ACID invariants, organization isolation, RBAC, and audit logging.
    """

    def __init__(self, db_path: str = ":memory:") -> None:
        self._lock = threading.RLock()
        if db_path != ":memory:":
            parent = os.path.dirname(os.path.abspath(db_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._init_schema()

    def _init_schema(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS organizations (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            slug TEXT UNIQUE NOT NULL,
            primary_phone TEXT NOT NULL,
            city TEXT NOT NULL DEFAULT 'Pune',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS organization_memberships (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            user_id TEXT NOT NULL REFERENCES users(id),
            role_code TEXT NOT NULL,
            scoped_property_ids TEXT NOT NULL DEFAULT '[]',
            custom_permissions TEXT NOT NULL DEFAULT '[]',
            is_active INTEGER NOT NULL DEFAULT 1,
            UNIQUE(organization_id, user_id)
        );

        CREATE TABLE IF NOT EXISTS properties (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            address_line TEXT NOT NULL,
            locality TEXT NOT NULL,
            city TEXT NOT NULL DEFAULT 'Pune',
            gender_policy TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            UNIQUE(organization_id, code)
        );

        CREATE TABLE IF NOT EXISTS buildings (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            UNIQUE(property_id, code)
        );

        CREATE TABLE IF NOT EXISTS floors (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            building_id TEXT NOT NULL REFERENCES buildings(id),
            floor_number INTEGER NOT NULL,
            floor_name TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1,
            UNIQUE(building_id, floor_number)
        );

        CREATE TABLE IF NOT EXISTS rooms (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            floor_id TEXT NOT NULL REFERENCES floors(id),
            room_number TEXT NOT NULL,
            room_type TEXT NOT NULL,
            target_capacity INTEGER NOT NULL,
            gender_policy TEXT NOT NULL,
            monthly_rent TEXT NOT NULL,
            security_deposit TEXT NOT NULL,
            facilities TEXT NOT NULL DEFAULT '[]',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            UNIQUE(floor_id, room_number)
        );

        CREATE TABLE IF NOT EXISTS beds (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            room_id TEXT NOT NULL REFERENCES rooms(id),
            bed_label TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'AVAILABLE',
            is_active INTEGER NOT NULL DEFAULT 1,
            UNIQUE(room_id, bed_label)
        );

        CREATE TABLE IF NOT EXISTS tenants (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            gender TEXT NOT NULL,
            permanent_address TEXT NOT NULL,
            emergency_contact_name TEXT NOT NULL,
            emergency_contact_phone TEXT NOT NULL,
            kyc_document_type TEXT NOT NULL,
            kyc_document_ref TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING_ADMISSION'
        );

        CREATE TABLE IF NOT EXISTS tenancies (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            building_id TEXT NOT NULL REFERENCES buildings(id),
            floor_id TEXT NOT NULL REFERENCES floors(id),
            room_id TEXT NOT NULL REFERENCES rooms(id),
            bed_id TEXT NOT NULL REFERENCES beds(id),
            admission_date TEXT NOT NULL,
            expected_checkout_date TEXT,
            actual_checkout_date TEXT,
            agreed_monthly_rent TEXT NOT NULL,
            agreed_security_deposit TEXT NOT NULL,
            payment_frequency TEXT NOT NULL DEFAULT 'MONTHLY',
            status TEXT NOT NULL DEFAULT 'ACTIVE'
        );

        -- Partial Unique Index: A bed CANNOT have two ACTIVE occupants simultaneously
        CREATE UNIQUE INDEX IF NOT EXISTS uq_one_active_tenancy_per_bed
        ON tenancies(bed_id) WHERE status = 'ACTIVE';

        CREATE TABLE IF NOT EXISTS admissions (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenancy_id TEXT NOT NULL UNIQUE REFERENCES tenancies(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            bed_id TEXT NOT NULL REFERENCES beds(id),
            admitted_by TEXT NOT NULL REFERENCES users(id),
            idempotency_key TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'CONFIRMED',
            created_at TEXT NOT NULL,
            UNIQUE(organization_id, idempotency_key)
        );

        CREATE TABLE IF NOT EXISTS checkout_records (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenancy_id TEXT NOT NULL UNIQUE REFERENCES tenancies(id),
            checkout_date TEXT NOT NULL,
            outstanding_rent_dues TEXT NOT NULL,
            damage_or_other_deductions TEXT NOT NULL,
            security_deposit_held TEXT NOT NULL,
            refundable_deposit_amount TEXT NOT NULL,
            additional_payable_by_tenant TEXT NOT NULL,
            settlement_status TEXT NOT NULL,
            processed_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS rent_obligations (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenancy_id TEXT NOT NULL REFERENCES tenancies(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            billing_period_start TEXT NOT NULL,
            billing_period_end TEXT NOT NULL,
            due_date TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT 'RENT',
            amount_due TEXT NOT NULL,
            amount_allocated TEXT NOT NULL DEFAULT '0.00',
            status TEXT NOT NULL DEFAULT 'PENDING'
        );

        CREATE TABLE IF NOT EXISTS payments (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            tenancy_id TEXT NOT NULL REFERENCES tenancies(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            receipt_number TEXT UNIQUE NOT NULL,
            idempotency_key TEXT NOT NULL,
            amount TEXT NOT NULL,
            currency TEXT NOT NULL DEFAULT 'INR',
            payment_date TEXT NOT NULL,
            payment_method TEXT NOT NULL,
            payment_category TEXT NOT NULL,
            reference_number TEXT,
            verification_status TEXT NOT NULL DEFAULT 'RECORDED',
            notes TEXT,
            recorded_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL,
            UNIQUE(organization_id, idempotency_key)
        );

        CREATE TABLE IF NOT EXISTS payment_allocations (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            payment_id TEXT NOT NULL REFERENCES payments(id),
            obligation_id TEXT NOT NULL REFERENCES rent_obligations(id),
            allocated_amount TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS security_deposits (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenancy_id TEXT NOT NULL UNIQUE REFERENCES tenancies(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            agreed_amount TEXT NOT NULL,
            collected_amount TEXT NOT NULL DEFAULT '0.00',
            deducted_amount TEXT NOT NULL DEFAULT '0.00',
            refunded_amount TEXT NOT NULL DEFAULT '0.00',
            status TEXT NOT NULL DEFAULT 'PENDING'
        );

        CREATE TABLE IF NOT EXISTS refunds_or_adjustments (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            tenancy_id TEXT NOT NULL REFERENCES tenancies(id),
            related_payment_id TEXT REFERENCES payments(id),
            entry_type TEXT NOT NULL,
            amount TEXT NOT NULL,
            reason TEXT NOT NULL,
            created_by TEXT NOT NULL REFERENCES users(id),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS food_menus (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            menu_date TEXT NOT NULL,
            meal_type TEXT NOT NULL,
            items_description TEXT NOT NULL,
            is_published INTEGER NOT NULL DEFAULT 1,
            UNIQUE(property_id, menu_date, meal_type)
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            published_at TEXT NOT NULL,
            expires_at TEXT,
            created_by TEXT NOT NULL REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS complaints (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            property_id TEXT NOT NULL REFERENCES properties(id),
            room_id TEXT NOT NULL REFERENCES rooms(id),
            tenant_id TEXT NOT NULL REFERENCES tenants(id),
            ticket_code TEXT UNIQUE NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL DEFAULT 'MEDIUM',
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            assigned_to TEXT REFERENCES users(id),
            resolved_at TEXT,
            resolution_notes TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            recipient_user_id TEXT NOT NULL REFERENCES users(id),
            event_type TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id TEXT PRIMARY KEY,
            organization_id TEXT NOT NULL REFERENCES organizations(id),
            actor_user_id TEXT NOT NULL REFERENCES users(id),
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            before_state TEXT,
            after_state TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS revoked_tokens (
            jti TEXT PRIMARY KEY,
            expires_at INTEGER NOT NULL
        );
        """
        self.conn.executescript(ddl)

    # --- Security & RBAC Helpers ---
    @staticmethod
    def hash_password(password: str) -> str:
        salt = secrets.token_hex(16)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
        return f"pbkdf2_sha256$200000${salt}${dk.hex()}"

    @staticmethod
    def verify_password(password: str, stored_hash: str) -> bool:
        parts = stored_hash.split("$")
        if len(parts) != 4:
            return False
        _, iterations, salt, hex_digest = parts
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations))
        return hmac.compare_digest(dk.hex(), hex_digest)

    def _require_permission(self, actor: ActorContext, permission: str, property_id: Optional[str] = None) -> None:
        membership = self.conn.execute(
            "SELECT * FROM organization_memberships WHERE organization_id = ? AND user_id = ? AND is_active = 1",
            (actor.organization_id, actor.user_id),
        ).fetchone()
        if not membership:
            raise CrossOrganizationAccessError("Actor is not an active member of the target organization.")
        role_code = membership["role_code"]
        allowed = set(ROLE_PERMISSIONS.get(role_code, set()))
        allowed.update(json.loads(membership["custom_permissions"]))
        if permission not in allowed:
            raise PermissionDeniedError(f"Role '{role_code}' lacks permission '{permission}'.")
        if property_id and role_code in ("PROPERTY_MANAGER", "STAFF"):
            scoped = json.loads(membership["scoped_property_ids"])
            if scoped and property_id not in scoped:
                raise PermissionDeniedError(f"Actor does not have access to property '{property_id}'.")

    def _assert_org_owns(self, table: str, record_id: str, organization_id: str) -> sqlite3.Row:
        row = self.conn.execute(f"SELECT * FROM {table} WHERE id = ?", (record_id,)).fetchone()
        if not row:
            raise ValidationError(f"{table} record '{record_id}' not found.")
        if row["organization_id"] != organization_id:
            raise CrossOrganizationAccessError(
                f"Cross-organization access violation: {table} '{record_id}' does not belong to organization '{organization_id}'."
            )
        return row

    def _audit(
        self,
        organization_id: str,
        actor_user_id: str,
        action: str,
        entity_type: str,
        entity_id: str,
        before_state: Optional[dict] = None,
        after_state: Optional[dict] = None,
    ) -> None:
        self.conn.execute(
            """INSERT INTO audit_logs (id, organization_id, actor_user_id, action, entity_type, entity_id, before_state, after_state, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                organization_id,
                actor_user_id,
                action,
                entity_type,
                entity_id,
                json.dumps(before_state) if before_state else None,
                json.dumps(after_state) if after_state else None,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    # --- Phase 1: Registration, Organization & Staff RBAC ---
    def register_owner_and_organization(
        self, full_name: str, email: str, phone: str, password: str, org_name: str, slug: str, city: str = "Pune"
    ) -> ActorContext:
        with self._lock:
            now = datetime.now(timezone.utc).isoformat()
            org_id = str(uuid.uuid4())
            user_id = str(uuid.uuid4())
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                self.conn.execute(
                    "INSERT INTO organizations (id, name, slug, primary_phone, city, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (org_id, org_name, slug, phone, city, now),
                )
                self.conn.execute(
                    "INSERT INTO users (id, email, phone, full_name, password_hash, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (user_id, email, phone, full_name, self.hash_password(password), now),
                )
                self.conn.execute(
                    """INSERT INTO organization_memberships (id, organization_id, user_id, role_code, scoped_property_ids, custom_permissions, is_active)
                       VALUES (?, ?, ?, 'OWNER', '[]', '[]', 1)""",
                    (str(uuid.uuid4()), org_id, user_id),
                )
                self.conn.execute("COMMIT")
                return ActorContext(user_id=user_id, organization_id=org_id, role="OWNER")
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def add_staff_member(
        self,
        actor: ActorContext,
        full_name: str,
        email: str,
        phone: str,
        password: str,
        role_code: str,
        scoped_property_ids: Optional[List[str]] = None,
        custom_permissions: Optional[List[str]] = None,
    ) -> ActorContext:
        with self._lock:
            self._require_permission(actor, "staff:manage")
            user_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                self.conn.execute(
                    "INSERT INTO users (id, email, phone, full_name, password_hash, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (user_id, email, phone, full_name, self.hash_password(password), now),
                )
                self.conn.execute(
                    """INSERT INTO organization_memberships
                       (id, organization_id, user_id, role_code, scoped_property_ids, custom_permissions, is_active)
                       VALUES (?, ?, ?, ?, ?, ?, 1)""",
                    (
                        str(uuid.uuid4()),
                        actor.organization_id,
                        user_id,
                        role_code,
                        json.dumps(scoped_property_ids or []),
                        json.dumps(custom_permissions or []),
                    ),
                )
                self._audit(
                    actor.organization_id,
                    actor.user_id,
                    "STAFF_MEMBER_ADDED",
                    "organization_memberships",
                    user_id,
                    after_state={"role_code": role_code, "scoped_property_ids": scoped_property_ids or []},
                )
                self.conn.execute("COMMIT")
                return ActorContext(
                    user_id=user_id,
                    organization_id=actor.organization_id,
                    role=role_code,
                    scoped_property_ids=scoped_property_ids or [],
                    custom_permissions=custom_permissions or [],
                )
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    # --- Phase 2: Property Hierarchy & Derived Occupancy ---
    def create_property(
        self, actor: ActorContext, code: str, name: str, address_line: str, locality: str, gender_policy: str = "MALE_ONLY", city: str = "Pune"
    ) -> str:
        with self._lock:
            self._require_permission(actor, "property:create")
            prop_id = str(uuid.uuid4())
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                self.conn.execute(
                    """INSERT INTO properties (id, organization_id, code, name, address_line, locality, city, gender_policy, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')""",
                    (prop_id, actor.organization_id, code, name, address_line, locality, city, gender_policy),
                )
                self._audit(actor.organization_id, actor.user_id, "PROPERTY_CREATED", "properties", prop_id, after_state={"name": name, "code": code})
                self.conn.execute("COMMIT")
                return prop_id
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def create_building(self, actor: ActorContext, property_id: str, code: str, name: str) -> str:
        with self._lock:
            self._assert_org_owns("properties", property_id, actor.organization_id)
            self._require_permission(actor, "hierarchy:manage", property_id=property_id)
            b_id = str(uuid.uuid4())
            self.conn.execute(
                "INSERT INTO buildings (id, organization_id, property_id, code, name, is_active) VALUES (?, ?, ?, ?, ?, 1)",
                (b_id, actor.organization_id, property_id, code, name),
            )
            return b_id

    def create_floor(self, actor: ActorContext, building_id: str, floor_number: int, floor_name: str) -> str:
        with self._lock:
            b = self._assert_org_owns("buildings", building_id, actor.organization_id)
            self._require_permission(actor, "hierarchy:manage", property_id=b["property_id"])
            f_id = str(uuid.uuid4())
            self.conn.execute(
                "INSERT INTO floors (id, organization_id, building_id, floor_number, floor_name, is_active) VALUES (?, ?, ?, ?, ?, 1)",
                (f_id, actor.organization_id, building_id, floor_number, floor_name),
            )
            return f_id

    def create_room(
        self,
        actor: ActorContext,
        floor_id: str,
        room_number: str,
        room_type: str,
        target_capacity: int,
        monthly_rent: Any,
        security_deposit: Any,
        gender_policy: str = "MALE_ONLY",
        facilities: Optional[List[str]] = None,
    ) -> str:
        with self._lock:
            fl = self._assert_org_owns("floors", floor_id, actor.organization_id)
            b = self._assert_org_owns("buildings", fl["building_id"], actor.organization_id)
            self._require_permission(actor, "hierarchy:manage", property_id=b["property_id"])
            rent_dec = to_inr(monthly_rent)
            dep_dec = to_inr(security_deposit)
            r_id = str(uuid.uuid4())
            self.conn.execute(
                """INSERT INTO rooms (id, organization_id, floor_id, room_number, room_type, target_capacity, gender_policy, monthly_rent, security_deposit, facilities, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE')""",
                (r_id, actor.organization_id, floor_id, room_number, room_type, target_capacity, gender_policy, str(rent_dec), str(dep_dec), json.dumps(facilities or [])),
            )
            return r_id

    def create_bed(self, actor: ActorContext, room_id: str, bed_label: str, status: str = "AVAILABLE") -> str:
        with self._lock:
            rm = self._assert_org_owns("rooms", room_id, actor.organization_id)
            fl = self._assert_org_owns("floors", rm["floor_id"], actor.organization_id)
            b = self._assert_org_owns("buildings", fl["building_id"], actor.organization_id)
            self._require_permission(actor, "hierarchy:manage", property_id=b["property_id"])
            bed_id = str(uuid.uuid4())
            is_active = 0 if status == "INACTIVE" else 1
            self.conn.execute(
                "INSERT INTO beds (id, organization_id, room_id, bed_label, status, is_active) VALUES (?, ?, ?, ?, ?, ?)",
                (bed_id, actor.organization_id, room_id, bed_label, status, is_active),
            )
            return bed_id

    def update_bed_status(self, actor: ActorContext, bed_id: str, new_status: str) -> None:
        with self._lock:
            bed = self._assert_org_owns("beds", bed_id, actor.organization_id)
            rm = self._assert_org_owns("rooms", bed["room_id"], actor.organization_id)
            fl = self._assert_org_owns("floors", rm["floor_id"], actor.organization_id)
            b = self._assert_org_owns("buildings", fl["building_id"], actor.organization_id)
            self._require_permission(actor, "hierarchy:manage", property_id=b["property_id"])
            active_tenancy = self.conn.execute(
                "SELECT id FROM tenancies WHERE bed_id = ? AND status = 'ACTIVE'", (bed_id,)
            ).fetchone()
            if active_tenancy and new_status != "OCCUPIED":
                raise ValidationError("Cannot change bed status away from OCCUPIED while an active tenancy exists.")
            is_active = 0 if new_status == "INACTIVE" else 1
            self.conn.execute("UPDATE beds SET status = ?, is_active = ? WHERE id = ?", (new_status, is_active, bed_id))

    def get_room_occupancy(self, actor: ActorContext, room_id: str) -> Dict[str, Any]:
        rm = self._assert_org_owns("rooms", room_id, actor.organization_id)
        self._require_permission(actor, "property:read")
        beds = self.conn.execute("SELECT * FROM beds WHERE room_id = ?", (room_id,)).fetchall()
        active_beds = [b for b in beds if b["status"] != "INACTIVE" and b["is_active"] == 1]
        occupied = [b for b in active_beds if b["status"] == "OCCUPIED"]
        available = [b for b in active_beds if b["status"] == "AVAILABLE"]
        maintenance = [b for b in active_beds if b["status"] == "MAINTENANCE"]
        reserved = [b for b in active_beds if b["status"] == "RESERVED"]
        total_active = len(active_beds)
        occupancy_pct = round((len(occupied) / total_active) * 100.0, 2) if total_active > 0 else 0.0
        return {
            "room_id": room_id,
            "room_number": rm["room_number"],
            "total_active_beds": total_active,
            "occupied_beds": len(occupied),
            "available_beds": len(available),
            "maintenance_beds": len(maintenance),
            "reserved_beds": len(reserved),
            "inactive_beds": len(beds) - total_active,
            "occupancy_percentage": occupancy_pct,
        }

    # --- Phase 3: Tenant Registration, Transactional Admission & Checkout ---
    def create_tenant(
        self,
        actor: ActorContext,
        full_name: str,
        phone: str,
        gender: str,
        permanent_address: str,
        emergency_contact_name: str,
        emergency_contact_phone: str,
        kyc_document_type: str,
        kyc_document_ref: str,
        email: Optional[str] = None,
    ) -> str:
        with self._lock:
            self._require_permission(actor, "tenant:write")
            tenant_id = str(uuid.uuid4())
            self.conn.execute(
                """INSERT INTO tenants
                   (id, organization_id, full_name, phone, email, gender, permanent_address,
                    emergency_contact_name, emergency_contact_phone, kyc_document_type, kyc_document_ref, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_ADMISSION')""",
                (
                    tenant_id,
                    actor.organization_id,
                    full_name,
                    phone,
                    email,
                    gender,
                    permanent_address,
                    emergency_contact_name,
                    emergency_contact_phone,
                    kyc_document_type,
                    kyc_document_ref,
                ),
            )
            return tenant_id

    def admit_tenant(
        self,
        actor: ActorContext,
        tenant_id: str,
        bed_id: str,
        admission_date: str,
        agreed_monthly_rent: Any,
        agreed_security_deposit: Any,
        idempotency_key: str,
        expected_checkout_date: Optional[str] = None,
    ) -> Dict[str, str]:
        """
        Transactional Admission Workflow (Section 8):
        Locks bed, verifies organization ownership & bed availability, creates active tenancy,
        creates admission record, initializes first month rent obligation & security deposit ledger,
        marks bed OCCUPIED, marks tenant ACTIVE, and writes audit log.
        """
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                tenant = self._assert_org_owns("tenants", tenant_id, actor.organization_id)
                bed = self._assert_org_owns("beds", bed_id, actor.organization_id)
                room = self._assert_org_owns("rooms", bed["room_id"], actor.organization_id)
                floor = self._assert_org_owns("floors", room["floor_id"], actor.organization_id)
                building = self._assert_org_owns("buildings", floor["building_id"], actor.organization_id)
                prop = self._assert_org_owns("properties", building["property_id"], actor.organization_id)

                self._require_permission(actor, "admission:execute", property_id=prop["id"])

                # Check idempotency
                existing_adm = self.conn.execute(
                    "SELECT * FROM admissions WHERE organization_id = ? AND idempotency_key = ?",
                    (actor.organization_id, idempotency_key),
                ).fetchone()
                if existing_adm:
                    raise DuplicateIdempotencyError(f"Duplicate admission submission for idempotency_key '{idempotency_key}'.")

                # Check bed eligibility
                if bed["status"] != "AVAILABLE" or bed["is_active"] != 1:
                    raise BedUnavailableError(f"Bed '{bed['bed_label']}' is currently '{bed['status']}' and cannot be allocated.")

                active_on_bed = self.conn.execute(
                    "SELECT id FROM tenancies WHERE bed_id = ? AND status = 'ACTIVE'", (bed_id,)
                ).fetchone()
                if active_on_bed:
                    raise BedUnavailableError(f"Bed '{bed['bed_label']}' already has an active occupant.")

                # Gender restriction check
                if prop["gender_policy"] == "MALE_ONLY" and tenant["gender"] != "MALE":
                    raise ValidationError("Cannot admit a non-male tenant into a MALE_ONLY property.")
                if prop["gender_policy"] == "FEMALE_ONLY" and tenant["gender"] != "FEMALE":
                    raise ValidationError("Cannot admit a non-female tenant into a FEMALE_ONLY property.")

                rent_dec = to_inr(agreed_monthly_rent)
                dep_dec = to_inr(agreed_security_deposit)

                tenancy_id = str(uuid.uuid4())
                admission_id = str(uuid.uuid4())
                obligation_id = str(uuid.uuid4())
                deposit_id = str(uuid.uuid4())
                now = datetime.now(timezone.utc).isoformat()

                self.conn.execute(
                    """INSERT INTO tenancies
                       (id, organization_id, tenant_id, property_id, building_id, floor_id, room_id, bed_id,
                        admission_date, expected_checkout_date, agreed_monthly_rent, agreed_security_deposit, payment_frequency, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MONTHLY', 'ACTIVE')""",
                    (
                        tenancy_id,
                        actor.organization_id,
                        tenant_id,
                        prop["id"],
                        building["id"],
                        floor["id"],
                        room["id"],
                        bed_id,
                        admission_date,
                        expected_checkout_date,
                        str(rent_dec),
                        str(dep_dec),
                    ),
                )

                self.conn.execute(
                    """INSERT INTO admissions
                       (id, organization_id, tenancy_id, tenant_id, bed_id, admitted_by, idempotency_key, status, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, 'CONFIRMED', ?)""",
                    (admission_id, actor.organization_id, tenancy_id, tenant_id, bed_id, actor.user_id, idempotency_key, now),
                )

                # Initial Rent Obligation
                self.conn.execute(
                    """INSERT INTO rent_obligations
                       (id, organization_id, tenancy_id, tenant_id, property_id, billing_period_start, billing_period_end,
                        due_date, category, amount_due, amount_allocated, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'RENT', ?, '0.00', 'PENDING')""",
                    (obligation_id, actor.organization_id, tenancy_id, tenant_id, prop["id"], admission_date, admission_date, admission_date, str(rent_dec)),
                )

                # Security Deposit Liability Record (kept strictly separate from rent revenue)
                self.conn.execute(
                    """INSERT INTO security_deposits
                       (id, organization_id, tenancy_id, tenant_id, property_id, agreed_amount, collected_amount, deducted_amount, refunded_amount, status)
                       VALUES (?, ?, ?, ?, ?, ?, '0.00', '0.00', '0.00', 'PENDING')""",
                    (deposit_id, actor.organization_id, tenancy_id, tenant_id, prop["id"], str(dep_dec)),
                )

                # Update Bed & Tenant status
                self.conn.execute("UPDATE beds SET status = 'OCCUPIED' WHERE id = ?", (bed_id,))
                self.conn.execute("UPDATE tenants SET status = 'ACTIVE' WHERE id = ?", (tenant_id,))

                self._audit(
                    actor.organization_id,
                    actor.user_id,
                    "TENANT_ADMITTED",
                    "tenancies",
                    tenancy_id,
                    before_state={"bed_status": "AVAILABLE"},
                    after_state={"bed_status": "OCCUPIED", "tenant_id": tenant_id, "bed_id": bed_id},
                )
                self.conn.execute("COMMIT")
                return {
                    "tenancy_id": tenancy_id,
                    "admission_id": admission_id,
                    "rent_obligation_id": obligation_id,
                    "security_deposit_id": deposit_id,
                }
            except sqlite3.IntegrityError as exc:
                self.conn.execute("ROLLBACK")
                raise BedUnavailableError(f"Database constraint prevented double bed allocation: {exc}") from exc
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    # --- Phase 4: Financial Management, Partial Payments, Allocations & Ledger ---
    def create_rent_obligation(
        self,
        actor: ActorContext,
        tenancy_id: str,
        billing_period_start: str,
        billing_period_end: str,
        due_date: str,
        amount_due: Any,
        category: str = "RENT",
    ) -> str:
        with self._lock:
            tenancy = self._assert_org_owns("tenancies", tenancy_id, actor.organization_id)
            self._require_permission(actor, "payment:record", property_id=tenancy["property_id"])
            amt_dec = to_inr(amount_due)
            ob_id = str(uuid.uuid4())
            self.conn.execute(
                """INSERT INTO rent_obligations
                   (id, organization_id, tenancy_id, tenant_id, property_id, billing_period_start, billing_period_end,
                    due_date, category, amount_due, amount_allocated, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '0.00', 'PENDING')""",
                (
                    ob_id,
                    actor.organization_id,
                    tenancy_id,
                    tenancy["tenant_id"],
                    tenancy["property_id"],
                    billing_period_start,
                    billing_period_end,
                    due_date,
                    category,
                    str(amt_dec),
                ),
            )
            return ob_id

    def record_payment(
        self,
        actor: ActorContext,
        tenancy_id: str,
        amount: Any,
        payment_date: str,
        payment_method: str,
        payment_category: str,
        idempotency_key: str,
        allocations: Optional[List[Dict[str, Any]]] = None,
        reference_number: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Records a manual payment (CASH, UPI, BANK_TRANSFER) with idempotency protection.
        Supports partial payments and allocating one payment across multiple rent obligations,
        or recording a SECURITY_DEPOSIT payment into the dedicated deposit ledger.
        """
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                tenancy = self._assert_org_owns("tenancies", tenancy_id, actor.organization_id)
                self._require_permission(actor, "payment:record", property_id=tenancy["property_id"])

                dup = self.conn.execute(
                    "SELECT id FROM payments WHERE organization_id = ? AND idempotency_key = ?",
                    (actor.organization_id, idempotency_key),
                ).fetchone()
                if dup:
                    raise DuplicateIdempotencyError(f"Duplicate payment submission for idempotency_key '{idempotency_key}'.")

                amt_dec = to_inr(amount)
                if amt_dec <= Decimal("0.00"):
                    raise ValidationError("Payment amount must be strictly positive.")

                payment_id = str(uuid.uuid4())
                receipt_no = f"RCP-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
                now = datetime.now(timezone.utc).isoformat()

                self.conn.execute(
                    """INSERT INTO payments
                       (id, organization_id, tenant_id, tenancy_id, property_id, receipt_number, idempotency_key,
                        amount, currency, payment_date, payment_method, payment_category, reference_number,
                        verification_status, notes, recorded_by, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'INR', ?, ?, ?, ?, 'RECORDED', ?, ?, ?)""",
                    (
                        payment_id,
                        actor.organization_id,
                        tenancy["tenant_id"],
                        tenancy_id,
                        tenancy["property_id"],
                        receipt_no,
                        idempotency_key,
                        str(amt_dec),
                        payment_date,
                        payment_method,
                        payment_category,
                        reference_number,
                        notes,
                        actor.user_id,
                        now,
                    ),
                )

                if payment_category == "SECURITY_DEPOSIT":
                    dep = self.conn.execute("SELECT * FROM security_deposits WHERE tenancy_id = ?", (tenancy_id,)).fetchone()
                    new_collected = to_inr(dep["collected_amount"]) + amt_dec
                    status = "HELD" if new_collected >= to_inr(dep["agreed_amount"]) else "PENDING"
                    self.conn.execute(
                        "UPDATE security_deposits SET collected_amount = ?, status = ? WHERE tenancy_id = ?",
                        (str(new_collected), status, tenancy_id),
                    )
                elif allocations:
                    total_allocated = Decimal("0.00")
                    for alloc in allocations:
                        ob = self._assert_org_owns("rent_obligations", alloc["obligation_id"], actor.organization_id)
                        if ob["tenancy_id"] != tenancy_id:
                            raise ValidationError("Obligation does not belong to this tenancy.")
                        alloc_dec = to_inr(alloc["amount"])
                        total_allocated += alloc_dec
                        cur_alloc = to_inr(ob["amount_allocated"])
                        due_dec = to_inr(ob["amount_due"])
                        if cur_alloc + alloc_dec > due_dec:
                            raise ValidationError("Allocated amount exceeds obligation balance.")
                        updated_alloc = cur_alloc + alloc_dec
                        ob_status = "PAID" if updated_alloc == due_dec else "PARTIAL"
                        self.conn.execute(
                            "UPDATE rent_obligations SET amount_allocated = ?, status = ? WHERE id = ?",
                            (str(updated_alloc), ob_status, ob["id"]),
                        )
                        self.conn.execute(
                            """INSERT INTO payment_allocations
                               (id, organization_id, payment_id, obligation_id, allocated_amount, created_at)
                               VALUES (?, ?, ?, ?, ?, ?)""",
                            (str(uuid.uuid4()), actor.organization_id, payment_id, ob["id"], str(alloc_dec), now),
                        )
                    if total_allocated > amt_dec:
                        raise ValidationError("Sum of allocations exceeds payment amount.")

                self._audit(
                    actor.organization_id,
                    actor.user_id,
                    "PAYMENT_RECORDED",
                    "payments",
                    payment_id,
                    after_state={"amount": str(amt_dec), "category": payment_category, "receipt_number": receipt_no},
                )
                self.conn.execute("COMMIT")
                return {"payment_id": payment_id, "receipt_number": receipt_no, "amount": str(amt_dec)}
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def modify_payment_directly(self, actor: ActorContext, payment_id: str, new_amount: Any) -> None:
        """
        Section 9 & 18 Rule 4: Historical payments CANNOT be silently modified or overwritten.
        Any attempt to directly mutate a payment raises ImmutableFinancialRecordError.
        """
        self._assert_org_owns("payments", payment_id, actor.organization_id)
        raise ImmutableFinancialRecordError(
            "Historical payment records are immutable. Use reverse_payment_with_adjustment() to record an audited reversal."
        )

    def reverse_payment_with_adjustment(self, actor: ActorContext, payment_id: str, reason: str) -> str:
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                pmt = self._assert_org_owns("payments", payment_id, actor.organization_id)
                self._require_permission(actor, "adjustment:create", property_id=pmt["property_id"])
                if pmt["verification_status"] == "REVERSED":
                    raise ValidationError("Payment is already reversed.")

                allocs = self.conn.execute("SELECT * FROM payment_allocations WHERE payment_id = ?", (payment_id,)).fetchall()
                for al in allocs:
                    ob = self.conn.execute("SELECT * FROM rent_obligations WHERE id = ?", (al["obligation_id"],)).fetchone()
                    new_alloc = to_inr(ob["amount_allocated"]) - to_inr(al["allocated_amount"])
                    new_status = "PENDING" if new_alloc == Decimal("0.00") else "PARTIAL"
                    self.conn.execute(
                        "UPDATE rent_obligations SET amount_allocated = ?, status = ? WHERE id = ?",
                        (str(new_alloc), new_status, ob["id"]),
                    )

                self.conn.execute("UPDATE payments SET verification_status = 'REVERSED' WHERE id = ?", (payment_id,))
                adj_id = str(uuid.uuid4())
                now = datetime.now(timezone.utc).isoformat()
                self.conn.execute(
                    """INSERT INTO refunds_or_adjustments
                       (id, organization_id, tenancy_id, related_payment_id, entry_type, amount, reason, created_by, created_at)
                       VALUES (?, ?, ?, ?, 'PAYMENT_REVERSAL', ?, ?, ?, ?)""",
                    (adj_id, actor.organization_id, pmt["tenancy_id"], payment_id, pmt["amount"], reason, actor.user_id, now),
                )
                self._audit(
                    actor.organization_id,
                    actor.user_id,
                    "PAYMENT_REVERSED",
                    "payments",
                    payment_id,
                    before_state={"verification_status": pmt["verification_status"]},
                    after_state={"verification_status": "REVERSED", "adjustment_id": adj_id, "reason": reason},
                )
                self.conn.execute("COMMIT")
                return adj_id
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    def get_tenancy_ledger(self, actor: ActorContext, tenancy_id: str) -> Dict[str, Decimal]:
        tenancy = self._assert_org_owns("tenancies", tenancy_id, actor.organization_id)
        self._require_permission(actor, "tenant:read", property_id=tenancy["property_id"])

        obs = self.conn.execute("SELECT * FROM rent_obligations WHERE tenancy_id = ?", (tenancy_id,)).fetchall()
        total_rent_due = sum((to_inr(o["amount_due"]) for o in obs), Decimal("0.00"))
        total_rent_allocated = sum((to_inr(o["amount_allocated"]) for o in obs), Decimal("0.00"))

        pmts = self.conn.execute(
            "SELECT * FROM payments WHERE tenancy_id = ? AND verification_status != 'REVERSED' AND payment_category = 'RENT'",
            (tenancy_id,),
        ).fetchall()
        total_rent_paid = sum((to_inr(p["amount"]) for p in pmts), Decimal("0.00"))

        dep = self.conn.execute("SELECT * FROM security_deposits WHERE tenancy_id = ?", (tenancy_id,)).fetchone()
        deposit_held = to_inr(dep["collected_amount"]) - to_inr(dep["deducted_amount"]) - to_inr(dep["refunded_amount"])

        outstanding_balance = max(Decimal("0.00"), total_rent_due - total_rent_allocated)
        advance_balance = max(Decimal("0.00"), total_rent_paid - total_rent_allocated)

        return {
            "total_rent_due": total_rent_due,
            "total_rent_paid": total_rent_paid,
            "total_rent_allocated": total_rent_allocated,
            "outstanding_balance": outstanding_balance,
            "advance_balance": advance_balance,
            "security_deposit_held": deposit_held,
        }

    # --- Checkout Workflow ---
    def checkout_tenancy(
        self,
        actor: ActorContext,
        tenancy_id: str,
        checkout_date: str,
        damage_deductions: Any = "0.00",
    ) -> Dict[str, Any]:
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                tenancy = self._assert_org_owns("tenancies", tenancy_id, actor.organization_id)
                self._require_permission(actor, "checkout:execute", property_id=tenancy["property_id"])
                if tenancy["status"] == "CHECKED_OUT":
                    raise ValidationError("Tenancy is already checked out.")

                ledger = self.get_tenancy_ledger(actor, tenancy_id)
                outstanding_dues = ledger["outstanding_balance"]
                damage_dec = to_inr(damage_deductions)
                deposit_held = ledger["security_deposit_held"]

                total_deductions = outstanding_dues + damage_dec
                if deposit_held >= total_deductions:
                    refundable = deposit_held - total_deductions
                    additional_payable = Decimal("0.00")
                    applied_deduction = total_deductions
                else:
                    refundable = Decimal("0.00")
                    additional_payable = total_deductions - deposit_held
                    applied_deduction = deposit_held

                checkout_id = str(uuid.uuid4())
                now = datetime.now(timezone.utc).isoformat()
                self.conn.execute(
                    """INSERT INTO checkout_records
                       (id, organization_id, tenancy_id, checkout_date, outstanding_rent_dues,
                        damage_or_other_deductions, security_deposit_held, refundable_deposit_amount,
                        additional_payable_by_tenant, settlement_status, processed_by, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'COMPLETED', ?, ?)""",
                    (
                        checkout_id,
                        actor.organization_id,
                        tenancy_id,
                        checkout_date,
                        str(outstanding_dues),
                        str(damage_dec),
                        str(deposit_held),
                        str(refundable),
                        str(additional_payable),
                        actor.user_id,
                        now,
                    ),
                )

                self.conn.execute(
                    "UPDATE security_deposits SET deducted_amount = ?, refunded_amount = ?, status = 'REFUNDED' WHERE tenancy_id = ?",
                    (str(applied_deduction), str(refundable), tenancy_id),
                )
                self.conn.execute(
                    "UPDATE tenancies SET status = 'CHECKED_OUT', actual_checkout_date = ? WHERE id = ?",
                    (checkout_date, tenancy_id),
                )
                self.conn.execute("UPDATE tenants SET status = 'CHECKED_OUT' WHERE id = ?", (tenancy["tenant_id"],))
                self.conn.execute("UPDATE beds SET status = 'AVAILABLE' WHERE id = ?", (tenancy["bed_id"],))

                self._audit(
                    actor.organization_id,
                    actor.user_id,
                    "TENANT_CHECKED_OUT",
                    "tenancies",
                    tenancy_id,
                    before_state={"status": tenancy["status"], "bed_status": "OCCUPIED"},
                    after_state={"status": "CHECKED_OUT", "bed_status": "AVAILABLE", "refundable_deposit": str(refundable)},
                )
                self.conn.execute("COMMIT")
                return {
                    "checkout_id": checkout_id,
                    "outstanding_rent_dues": outstanding_dues,
                    "damage_deductions": damage_dec,
                    "security_deposit_held": deposit_held,
                    "refundable_deposit_amount": refundable,
                    "additional_payable_by_tenant": additional_payable,
                }
            except Exception:
                self.conn.execute("ROLLBACK")
                raise

    # --- Phase 5: Operations (Food Menus, Announcements, Complaints) ---
    def publish_food_menu(
        self, actor: ActorContext, property_id: str, menu_date: str, meal_type: str, items_description: str
    ) -> str:
        with self._lock:
            self._assert_org_owns("properties", property_id, actor.organization_id)
            self._require_permission(actor, "food:manage", property_id=property_id)
            menu_id = str(uuid.uuid4())
            self.conn.execute(
                """INSERT INTO food_menus (id, organization_id, property_id, menu_date, meal_type, items_description, is_published)
                   VALUES (?, ?, ?, ?, ?, ?, 1)
                   ON CONFLICT(property_id, menu_date, meal_type)
                   DO UPDATE SET items_description = excluded.items_description""",
                (menu_id, actor.organization_id, property_id, menu_date, meal_type, items_description),
            )
            return menu_id

    def create_complaint(
        self, actor: ActorContext, property_id: str, room_id: str, tenant_id: str, category: str, description: str, priority: str = "MEDIUM"
    ) -> str:
        with self._lock:
            self._assert_org_owns("properties", property_id, actor.organization_id)
            self._assert_org_owns("rooms", room_id, actor.organization_id)
            self._assert_org_owns("tenants", tenant_id, actor.organization_id)
            self._require_permission(actor, "complaint:create", property_id=property_id)
            c_id = str(uuid.uuid4())
            code = f"CMP-{secrets.token_hex(3).upper()}"
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                """INSERT INTO complaints
                   (id, organization_id, property_id, room_id, tenant_id, ticket_code, category, priority, description, status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)""",
                (c_id, actor.organization_id, property_id, room_id, tenant_id, code, category, priority, description, now),
            )
            return c_id

    def update_complaint_status(
        self, actor: ActorContext, complaint_id: str, new_status: str, resolution_notes: Optional[str] = None
    ) -> None:
        with self._lock:
            cmp_row = self._assert_org_owns("complaints", complaint_id, actor.organization_id)
            self._require_permission(actor, "complaint:update", property_id=cmp_row["property_id"])
            resolved_at = datetime.now(timezone.utc).isoformat() if new_status in ("RESOLVED", "CLOSED") else None
            self.conn.execute(
                "UPDATE complaints SET status = ?, resolved_at = ?, resolution_notes = ? WHERE id = ?",
                (new_status, resolved_at, resolution_notes, complaint_id),
            )

    # --- Full-Stack Auth, Query & Analytics Methods ---
    def _get_effective_permissions(self, role_code: str, custom_permissions: List[str]) -> List[str]:
        allowed = set(ROLE_PERMISSIONS.get(role_code, set()))
        allowed.update(custom_permissions)
        return sorted(allowed)

    def _get_scoped_property_ids(self, actor: ActorContext) -> Optional[List[str]]:
        membership = self.conn.execute(
            "SELECT role_code, scoped_property_ids FROM organization_memberships WHERE organization_id = ? AND user_id = ? AND is_active = 1",
            (actor.organization_id, actor.user_id),
        ).fetchone()
        if not membership:
            raise CrossOrganizationAccessError("Actor is not an active member of the target organization.")
        if membership["role_code"] in ("PROPERTY_MANAGER", "STAFF"):
            scoped = json.loads(membership["scoped_property_ids"])
            return scoped if scoped else None
        return None

    def authenticate_user(self, email: str, password: str) -> Dict[str, Any]:
        user = self.conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?) AND is_active = 1",
            (email.strip(),),
        ).fetchone()
        if not user or not self.verify_password(password, user["password_hash"]):
            raise AuthenticationError("Invalid email or password.")

        rows = self.conn.execute(
            """SELECT om.*, o.name AS org_name, o.slug AS org_slug, o.city AS org_city
               FROM organization_memberships om
               JOIN organizations o ON o.id = om.organization_id
               WHERE om.user_id = ? AND om.is_active = 1 AND o.is_active = 1""",
            (user["id"],),
        ).fetchall()
        if not rows:
            raise AuthenticationError("No active organization membership found for user.")

        memberships = []
        for r in rows:
            custom_perms = json.loads(r["custom_permissions"])
            memberships.append({
                "organization_id": r["organization_id"],
                "organization_name": r["org_name"],
                "organization_slug": r["org_slug"],
                "city": r["org_city"],
                "role": r["role_code"],
                "scoped_property_ids": json.loads(r["scoped_property_ids"]),
                "permissions": self._get_effective_permissions(r["role_code"], custom_perms),
            })

        return {
            "user": {
                "id": user["id"],
                "email": user["email"],
                "phone": user["phone"],
                "full_name": user["full_name"],
            },
            "memberships": memberships,
        }

    def get_actor_profile(self, user_id: str, organization_id: str) -> Dict[str, Any]:
        user = self.conn.execute(
            "SELECT id, email, phone, full_name, is_active FROM users WHERE id = ? AND is_active = 1",
            (user_id,),
        ).fetchone()
        if not user:
            raise AuthenticationError("User not found or inactive.")

        membership = self.conn.execute(
            """SELECT om.*, o.name AS org_name, o.slug AS org_slug, o.city AS org_city
               FROM organization_memberships om
               JOIN organizations o ON o.id = om.organization_id
               WHERE om.user_id = ? AND om.organization_id = ? AND om.is_active = 1 AND o.is_active = 1""",
            (user_id, organization_id),
        ).fetchone()
        if not membership:
            raise CrossOrganizationAccessError("Actor is not an active member of the target organization.")

        scoped = json.loads(membership["scoped_property_ids"])
        custom = json.loads(membership["custom_permissions"])
        actor = ActorContext(
            user_id=user["id"],
            organization_id=organization_id,
            role=membership["role_code"],
            scoped_property_ids=scoped,
            custom_permissions=custom,
        )
        return {
            "actor": actor,
            "user": {
                "id": user["id"],
                "email": user["email"],
                "phone": user["phone"],
                "full_name": user["full_name"],
            },
            "organization": {
                "id": organization_id,
                "name": membership["org_name"],
                "slug": membership["org_slug"],
                "city": membership["org_city"],
            },
            "role": membership["role_code"],
            "scoped_property_ids": scoped,
            "permissions": self._get_effective_permissions(membership["role_code"], custom),
        }

    def revoke_token(self, jti: str, expires_at: int) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)",
                (jti, expires_at),
            )

    def is_token_revoked(self, jti: str) -> bool:
        row = self.conn.execute("SELECT jti FROM revoked_tokens WHERE jti = ?", (jti,)).fetchone()
        return row is not None

    def list_org_members(self, actor: ActorContext) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        rows = self.conn.execute(
            """SELECT om.id, om.user_id, om.role_code, om.scoped_property_ids, om.custom_permissions, om.is_active,
                      u.full_name, u.email, u.phone, u.created_at
               FROM organization_memberships om
               JOIN users u ON u.id = om.user_id
               WHERE om.organization_id = ?
               ORDER BY u.created_at DESC""",
            (actor.organization_id,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "user_id": r["user_id"],
                "full_name": r["full_name"],
                "email": r["email"],
                "phone": r["phone"],
                "role_code": r["role_code"],
                "scoped_property_ids": json.loads(r["scoped_property_ids"]),
                "custom_permissions": json.loads(r["custom_permissions"]),
                "is_active": bool(r["is_active"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def _compute_property_stats(self, property_id: str) -> Dict[str, Any]:
        beds = self.conn.execute(
            """SELECT b.status, b.is_active
               FROM beds b
               JOIN rooms r ON r.id = b.room_id
               JOIN floors f ON f.id = r.floor_id
               JOIN buildings bl ON bl.id = f.building_id
               WHERE bl.property_id = ?""",
            (property_id,),
        ).fetchall()
        active_beds = [b for b in beds if b["status"] != "INACTIVE" and b["is_active"] == 1]
        occupied = sum(1 for b in active_beds if b["status"] == "OCCUPIED")
        available = sum(1 for b in active_beds if b["status"] == "AVAILABLE")
        maintenance = sum(1 for b in active_beds if b["status"] == "MAINTENANCE")
        total_active = len(active_beds)
        occupancy_pct = round((occupied / total_active) * 100.0, 2) if total_active > 0 else 0.0
        return {
            "total_active_beds": total_active,
            "occupied_beds": occupied,
            "available_beds": available,
            "maintenance_beds": maintenance,
            "occupancy_percentage": occupancy_pct,
        }

    def list_properties(self, actor: ActorContext) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        scoped = self._get_scoped_property_ids(actor)
        rows = self.conn.execute(
            "SELECT * FROM properties WHERE organization_id = ? ORDER BY name ASC",
            (actor.organization_id,),
        ).fetchall()
        result = []
        for r in rows:
            if scoped is not None and r["id"] not in scoped:
                continue
            item = dict(r)
            item.update(self._compute_property_stats(r["id"]))
            result.append(item)
        return result

    def get_property_detail(self, actor: ActorContext, property_id: str) -> Dict[str, Any]:
        prop = self._assert_org_owns("properties", property_id, actor.organization_id)
        self._require_permission(actor, "property:read", property_id=property_id)
        item = dict(prop)
        item.update(self._compute_property_stats(property_id))
        return item

    def update_property(
        self,
        actor: ActorContext,
        property_id: str,
        name: Optional[str] = None,
        address_line: Optional[str] = None,
        locality: Optional[str] = None,
        city: Optional[str] = None,
        gender_policy: Optional[str] = None,
        status: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            prop = self._assert_org_owns("properties", property_id, actor.organization_id)
            self._require_permission(actor, "property:write", property_id=property_id)
            updates = {
                "name": name if name is not None else prop["name"],
                "address_line": address_line if address_line is not None else prop["address_line"],
                "locality": locality if locality is not None else prop["locality"],
                "city": city if city is not None else prop["city"],
                "gender_policy": gender_policy if gender_policy is not None else prop["gender_policy"],
                "status": status if status is not None else prop["status"],
            }
            self.conn.execute(
                """UPDATE properties
                   SET name = ?, address_line = ?, locality = ?, city = ?, gender_policy = ?, status = ?
                   WHERE id = ?""",
                (updates["name"], updates["address_line"], updates["locality"], updates["city"], updates["gender_policy"], updates["status"], property_id),
            )
            self._audit(actor.organization_id, actor.user_id, "PROPERTY_UPDATED", "properties", property_id, before_state=dict(prop), after_state=updates)
            return self.get_property_detail(actor, property_id)

    def deactivate_property(self, actor: ActorContext, property_id: str) -> None:
        with self._lock:
            prop = self._assert_org_owns("properties", property_id, actor.organization_id)
            self._require_permission(actor, "property:deactivate", property_id=property_id)
            active = self.conn.execute(
                "SELECT COUNT(*) AS cnt FROM tenancies WHERE property_id = ? AND status IN ('ACTIVE', 'NOTICE_PERIOD')",
                (property_id,),
            ).fetchone()
            if active and active["cnt"] > 0:
                raise ValidationError("Cannot deactivate property while active tenancies exist.")
            self.conn.execute("UPDATE properties SET status = 'INACTIVE' WHERE id = ?", (property_id,))
            self._audit(actor.organization_id, actor.user_id, "PROPERTY_DEACTIVATED", "properties", property_id, before_state={"status": prop["status"]}, after_state={"status": "INACTIVE"})

    def list_buildings(self, actor: ActorContext, property_id: str) -> List[Dict[str, Any]]:
        self._assert_org_owns("properties", property_id, actor.organization_id)
        self._require_permission(actor, "property:read", property_id=property_id)
        rows = self.conn.execute(
            "SELECT * FROM buildings WHERE property_id = ? AND organization_id = ? ORDER BY code ASC",
            (property_id, actor.organization_id),
        ).fetchall()
        return [dict(r) for r in rows]

    def list_floors(self, actor: ActorContext, building_id: str) -> List[Dict[str, Any]]:
        b = self._assert_org_owns("buildings", building_id, actor.organization_id)
        self._require_permission(actor, "property:read", property_id=b["property_id"])
        rows = self.conn.execute(
            "SELECT * FROM floors WHERE building_id = ? AND organization_id = ? ORDER BY floor_number ASC",
            (building_id, actor.organization_id),
        ).fetchall()
        return [dict(r) for r in rows]

    def list_rooms(self, actor: ActorContext, floor_id: str) -> List[Dict[str, Any]]:
        fl = self._assert_org_owns("floors", floor_id, actor.organization_id)
        b = self._assert_org_owns("buildings", fl["building_id"], actor.organization_id)
        self._require_permission(actor, "property:read", property_id=b["property_id"])
        rows = self.conn.execute(
            "SELECT * FROM rooms WHERE floor_id = ? AND organization_id = ? ORDER BY room_number ASC",
            (floor_id, actor.organization_id),
        ).fetchall()
        rooms = []
        for r in rows:
            item = dict(r)
            item["facilities"] = json.loads(r["facilities"])
            item["occupancy"] = self.get_room_occupancy(actor, r["id"])
            item["beds"] = self.list_beds(actor, r["id"])
            rooms.append(item)
        return rooms

    def list_beds(self, actor: ActorContext, room_id: str) -> List[Dict[str, Any]]:
        rm = self._assert_org_owns("rooms", room_id, actor.organization_id)
        fl = self._assert_org_owns("floors", rm["floor_id"], actor.organization_id)
        b = self._assert_org_owns("buildings", fl["building_id"], actor.organization_id)
        self._require_permission(actor, "property:read", property_id=b["property_id"])
        rows = self.conn.execute(
            """SELECT beds.*, t.id AS tenancy_id, tn.full_name AS occupant_name, tn.id AS occupant_tenant_id
               FROM beds
               LEFT JOIN tenancies t ON t.bed_id = beds.id AND t.status IN ('ACTIVE', 'NOTICE_PERIOD')
               LEFT JOIN tenants tn ON tn.id = t.tenant_id
               WHERE beds.room_id = ? AND beds.organization_id = ?
               ORDER BY beds.bed_label ASC""",
            (room_id, actor.organization_id),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "organization_id": r["organization_id"],
                "room_id": r["room_id"],
                "bed_label": r["bed_label"],
                "status": r["status"],
                "is_active": bool(r["is_active"]),
                "tenancy_id": r["tenancy_id"],
                "occupant_name": r["occupant_name"],
                "occupant_tenant_id": r["occupant_tenant_id"],
            }
            for r in rows
        ]

    def get_property_hierarchy(self, actor: ActorContext, property_id: str) -> Dict[str, Any]:
        prop = self.get_property_detail(actor, property_id)
        buildings = self.list_buildings(actor, property_id)
        for b in buildings:
            floors = self.list_floors(actor, b["id"])
            for fl in floors:
                fl["rooms"] = self.list_rooms(actor, fl["id"])
            b["floors"] = floors
        prop["buildings"] = buildings
        return prop

    def list_tenants(self, actor: ActorContext, status: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "tenant:read")
        scoped = self._get_scoped_property_ids(actor)
        rows = self.conn.execute(
            """SELECT tn.*,
                      t.id AS active_tenancy_id,
                      t.property_id AS active_property_id,
                      t.bed_id AS active_bed_id,
                      t.agreed_monthly_rent,
                      t.agreed_security_deposit,
                      t.admission_date,
                      p.name AS property_name,
                      r.room_number,
                      b.bed_label
               FROM tenants tn
               LEFT JOIN tenancies t ON t.tenant_id = tn.id AND t.status IN ('ACTIVE', 'NOTICE_PERIOD')
               LEFT JOIN properties p ON p.id = t.property_id
               LEFT JOIN rooms r ON r.id = t.room_id
               LEFT JOIN beds b ON b.id = t.bed_id
               WHERE tn.organization_id = ?
               ORDER BY tn.full_name ASC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for row in rows:
            if status and row["status"] != status:
                continue
            if scoped is not None and row["active_property_id"] and row["active_property_id"] not in scoped:
                continue
            if search:
                q = search.strip().lower()
                if q not in row["full_name"].lower() and q not in row["phone"].lower() and (row["email"] or "").lower().find(q) == -1:
                    continue
            results.append(dict(row))
        return results

    def get_tenant_detail(self, actor: ActorContext, tenant_id: str) -> Dict[str, Any]:
        tn = self._assert_org_owns("tenants", tenant_id, actor.organization_id)
        self._require_permission(actor, "tenant:read")
        return dict(tn)

    def update_tenant(
        self,
        actor: ActorContext,
        tenant_id: str,
        full_name: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        permanent_address: Optional[str] = None,
        emergency_contact_name: Optional[str] = None,
        emergency_contact_phone: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            tn = self._assert_org_owns("tenants", tenant_id, actor.organization_id)
            self._require_permission(actor, "tenant:write")
            self.conn.execute(
                """UPDATE tenants
                   SET full_name = ?, phone = ?, email = ?, permanent_address = ?,
                       emergency_contact_name = ?, emergency_contact_phone = ?
                   WHERE id = ?""",
                (
                    full_name if full_name is not None else tn["full_name"],
                    phone if phone is not None else tn["phone"],
                    email if email is not None else tn["email"],
                    permanent_address if permanent_address is not None else tn["permanent_address"],
                    emergency_contact_name if emergency_contact_name is not None else tn["emergency_contact_name"],
                    emergency_contact_phone if emergency_contact_phone is not None else tn["emergency_contact_phone"],
                    tenant_id,
                ),
            )
            return self.get_tenant_detail(actor, tenant_id)

    def list_tenancies(self, actor: ActorContext, status: Optional[str] = None, property_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "tenant:read")
        scoped = self._get_scoped_property_ids(actor)
        rows = self.conn.execute(
            """SELECT t.*, tn.full_name AS tenant_name, tn.phone AS tenant_phone,
                      p.name AS property_name, b.name AS building_name, f.floor_name,
                      r.room_number, bd.bed_label
               FROM tenancies t
               JOIN tenants tn ON tn.id = t.tenant_id
               JOIN properties p ON p.id = t.property_id
               JOIN buildings b ON b.id = t.building_id
               JOIN floors f ON f.id = t.floor_id
               JOIN rooms r ON r.id = t.room_id
               JOIN beds bd ON bd.id = t.bed_id
               WHERE t.organization_id = ?
               ORDER BY t.admission_date DESC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for r in rows:
            if status and r["status"] != status:
                continue
            if property_id and r["property_id"] != property_id:
                continue
            if scoped is not None and r["property_id"] not in scoped:
                continue
            results.append(dict(r))
        return results

    def list_admissions(self, actor: ActorContext, property_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "tenant:read")
        scoped = self._get_scoped_property_ids(actor)
        rows = self.conn.execute(
            """SELECT a.*, tn.full_name AS tenant_name, tn.phone AS tenant_phone,
                      t.property_id, t.admission_date, t.agreed_monthly_rent, t.agreed_security_deposit, t.status AS tenancy_status,
                      p.name AS property_name, r.room_number, bd.bed_label
               FROM admissions a
               JOIN tenancies t ON t.id = a.tenancy_id
               JOIN tenants tn ON tn.id = a.tenant_id
               JOIN properties p ON p.id = t.property_id
               JOIN rooms r ON r.id = t.room_id
               JOIN beds bd ON bd.id = a.bed_id
               WHERE a.organization_id = ?
               ORDER BY a.created_at DESC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for r in rows:
            if property_id and r["property_id"] != property_id:
                continue
            if scoped is not None and r["property_id"] not in scoped:
                continue
            results.append(dict(r))
        return results

    def list_obligations(self, actor: ActorContext, tenancy_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "tenant:read")
        rows = self.conn.execute(
            """SELECT ro.*, tn.full_name AS tenant_name, p.name AS property_name
               FROM rent_obligations ro
               JOIN tenants tn ON tn.id = ro.tenant_id
               JOIN properties p ON p.id = ro.property_id
               WHERE ro.organization_id = ?
               ORDER BY ro.due_date DESC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for r in rows:
            if tenancy_id and r["tenancy_id"] != tenancy_id:
                continue
            if status and r["status"] != status:
                continue
            item = dict(r)
            item["balance_remaining"] = str(max(Decimal("0.00"), to_inr(r["amount_due"]) - to_inr(r["amount_allocated"])))
            results.append(item)
        return results

    def list_payments(self, actor: ActorContext, tenancy_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "tenant:read")
        rows = self.conn.execute(
            """SELECT pm.*, tn.full_name AS tenant_name, p.name AS property_name
               FROM payments pm
               JOIN tenants tn ON tn.id = pm.tenant_id
               JOIN properties p ON p.id = pm.property_id
               WHERE pm.organization_id = ?
               ORDER BY pm.created_at DESC""",
            (actor.organization_id,),
        ).fetchall()
        return [dict(r) for r in rows if not tenancy_id or r["tenancy_id"] == tenancy_id]

    def get_payment_detail(self, actor: ActorContext, payment_id: str) -> Dict[str, Any]:
        pm = self._assert_org_owns("payments", payment_id, actor.organization_id)
        self._require_permission(actor, "tenant:read", property_id=pm["property_id"])
        allocs = self.conn.execute(
            "SELECT * FROM payment_allocations WHERE payment_id = ?",
            (payment_id,),
        ).fetchall()
        item = dict(pm)
        item["allocations"] = [dict(a) for a in allocs]
        return item

    def verify_payment(self, actor: ActorContext, payment_id: str) -> Dict[str, Any]:
        with self._lock:
            pm = self._assert_org_owns("payments", payment_id, actor.organization_id)
            self._require_permission(actor, "payment:verify", property_id=pm["property_id"])
            if pm["verification_status"] == "REVERSED":
                raise ValidationError("Reversed payments cannot be verified.")
            self.conn.execute(
                "UPDATE payments SET verification_status = 'VERIFIED' WHERE id = ?",
                (payment_id,),
            )
            self._audit(
                actor.organization_id,
                actor.user_id,
                "PAYMENT_VERIFIED",
                "payments",
                payment_id,
                before_state={"verification_status": pm["verification_status"]},
                after_state={"verification_status": "VERIFIED"},
            )
            return self.get_payment_detail(actor, payment_id)

    def get_tenant_full_ledger(self, actor: ActorContext, tenant_id: str) -> Dict[str, Any]:
        tn = self._assert_org_owns("tenants", tenant_id, actor.organization_id)
        self._require_permission(actor, "tenant:read")
        tenancies = self.conn.execute(
            """SELECT t.*, p.name AS property_name, r.room_number, bd.bed_label
               FROM tenancies t
               JOIN properties p ON p.id = t.property_id
               JOIN rooms r ON r.id = t.room_id
               JOIN beds bd ON bd.id = t.bed_id
               WHERE t.tenant_id = ? AND t.organization_id = ?
               ORDER BY t.admission_date DESC""",
            (tenant_id, actor.organization_id),
        ).fetchall()

        obligations = self.conn.execute(
            "SELECT * FROM rent_obligations WHERE tenant_id = ? AND organization_id = ? ORDER BY due_date DESC",
            (tenant_id, actor.organization_id),
        ).fetchall()
        payments = self.conn.execute(
            "SELECT * FROM payments WHERE tenant_id = ? AND organization_id = ? ORDER BY created_at DESC",
            (tenant_id, actor.organization_id),
        ).fetchall()
        deposits = self.conn.execute(
            "SELECT * FROM security_deposits WHERE tenant_id = ? AND organization_id = ?",
            (tenant_id, actor.organization_id),
        ).fetchall()
        adjustments = self.conn.execute(
            """SELECT ra.* FROM refunds_or_adjustments ra
               JOIN tenancies t ON t.id = ra.tenancy_id
               WHERE t.tenant_id = ? AND ra.organization_id = ?
               ORDER BY ra.created_at DESC""",
            (tenant_id, actor.organization_id),
        ).fetchall()

        total_due = sum((to_inr(o["amount_due"]) for o in obligations), Decimal("0.00"))
        total_allocated = sum((to_inr(o["amount_allocated"]) for o in obligations), Decimal("0.00"))
        total_rent_paid = sum(
            (to_inr(p["amount"]) for p in payments if p["verification_status"] != "REVERSED" and p["payment_category"] == "RENT"),
            Decimal("0.00"),
        )
        deposit_held = sum(
            (to_inr(d["collected_amount"]) - to_inr(d["deducted_amount"]) - to_inr(d["refunded_amount"]) for d in deposits),
            Decimal("0.00"),
        )
        return {
            "tenant": dict(tn),
            "tenancies": [dict(t) for t in tenancies],
            "obligations": [dict(o) for o in obligations],
            "payments": [dict(p) for p in payments],
            "security_deposits": [dict(d) for d in deposits],
            "adjustments": [dict(a) for a in adjustments],
            "summary": {
                "total_rent_due": str(total_due),
                "total_rent_paid": str(total_rent_paid),
                "total_rent_allocated": str(total_allocated),
                "outstanding_balance": str(max(Decimal("0.00"), total_due - total_allocated)),
                "security_deposit_held": str(deposit_held),
            },
        }

    def list_food_menus(self, actor: ActorContext, property_id: Optional[str] = None, menu_date: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        rows = self.conn.execute(
            """SELECT fm.*, p.name AS property_name
               FROM food_menus fm
               JOIN properties p ON p.id = fm.property_id
               WHERE fm.organization_id = ?
               ORDER BY fm.menu_date DESC, fm.meal_type ASC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for r in rows:
            if property_id and r["property_id"] != property_id:
                continue
            if menu_date and r["menu_date"] != menu_date:
                continue
            item = dict(r)
            item["is_published"] = bool(r["is_published"])
            results.append(item)
        return results

    def update_food_menu(self, actor: ActorContext, menu_id: str, items_description: str, is_published: bool = True) -> Dict[str, Any]:
        with self._lock:
            menu = self._assert_org_owns("food_menus", menu_id, actor.organization_id)
            self._require_permission(actor, "food:manage", property_id=menu["property_id"])
            self.conn.execute(
                "UPDATE food_menus SET items_description = ?, is_published = ? WHERE id = ?",
                (items_description, 1 if is_published else 0, menu_id),
            )
            updated = self.conn.execute("SELECT * FROM food_menus WHERE id = ?", (menu_id,)).fetchone()
            item = dict(updated)
            item["is_published"] = bool(updated["is_published"])
            return item

    def create_announcement(
        self, actor: ActorContext, property_id: str, title: str, description: str, expires_at: Optional[str] = None
    ) -> str:
        with self._lock:
            self._assert_org_owns("properties", property_id, actor.organization_id)
            self._require_permission(actor, "announcement:manage", property_id=property_id)
            ann_id = str(uuid.uuid4())
            now = datetime.now(timezone.utc).isoformat()
            self.conn.execute(
                """INSERT INTO announcements (id, organization_id, property_id, title, description, published_at, expires_at, created_by)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (ann_id, actor.organization_id, property_id, title, description, now, expires_at, actor.user_id),
            )
            return ann_id

    def list_announcements(self, actor: ActorContext, property_id: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        rows = self.conn.execute(
            """SELECT a.*, p.name AS property_name, u.full_name AS author_name
               FROM announcements a
               JOIN properties p ON p.id = a.property_id
               JOIN users u ON u.id = a.created_by
               WHERE a.organization_id = ?
               ORDER BY a.published_at DESC""",
            (actor.organization_id,),
        ).fetchall()
        return [dict(r) for r in rows if not property_id or r["property_id"] == property_id]

    def list_complaints(self, actor: ActorContext, property_id: Optional[str] = None, status: Optional[str] = None) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        rows = self.conn.execute(
            """SELECT c.*, p.name AS property_name, r.room_number, tn.full_name AS tenant_name
               FROM complaints c
               JOIN properties p ON p.id = c.property_id
               JOIN rooms r ON r.id = c.room_id
               JOIN tenants tn ON tn.id = c.tenant_id
               WHERE c.organization_id = ?
               ORDER BY c.created_at DESC""",
            (actor.organization_id,),
        ).fetchall()
        results = []
        for r in rows:
            if property_id and r["property_id"] != property_id:
                continue
            if status and r["status"] != status:
                continue
            results.append(dict(r))
        return results

    def get_dashboard_overview(self, actor: ActorContext) -> Dict[str, Any]:
        self._require_permission(actor, "property:read")
        properties = self.list_properties(actor)
        total_active_beds = sum(p["total_active_beds"] for p in properties)
        occupied_beds = sum(p["occupied_beds"] for p in properties)
        available_beds = sum(p["available_beds"] for p in properties)
        maintenance_beds = sum(p["maintenance_beds"] for p in properties)
        occupancy_pct = round((occupied_beds / total_active_beds) * 100.0, 2) if total_active_beds > 0 else 0.0

        obs = self.conn.execute(
            "SELECT amount_due, amount_allocated FROM rent_obligations WHERE organization_id = ?",
            (actor.organization_id,),
        ).fetchall()
        total_due = sum((to_inr(o["amount_due"]) for o in obs), Decimal("0.00"))
        total_allocated = sum((to_inr(o["amount_allocated"]) for o in obs), Decimal("0.00"))
        pending_dues = max(Decimal("0.00"), total_due - total_allocated)

        rent_pmts = self.conn.execute(
            "SELECT amount FROM payments WHERE organization_id = ? AND verification_status != 'REVERSED' AND payment_category = 'RENT'",
            (actor.organization_id,),
        ).fetchall()
        rent_collected = sum((to_inr(p["amount"]) for p in rent_pmts), Decimal("0.00"))

        deposits = self.conn.execute(
            "SELECT collected_amount, deducted_amount, refunded_amount FROM security_deposits WHERE organization_id = ?",
            (actor.organization_id,),
        ).fetchall()
        deposits_held = sum(
            (to_inr(d["collected_amount"]) - to_inr(d["deducted_amount"]) - to_inr(d["refunded_amount"]) for d in deposits),
            Decimal("0.00"),
        )

        active_tenancies = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM tenancies WHERE organization_id = ? AND status IN ('ACTIVE', 'NOTICE_PERIOD')",
            (actor.organization_id,),
        ).fetchone()["cnt"]
        open_complaints = self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM complaints WHERE organization_id = ? AND status IN ('OPEN', 'ASSIGNED', 'IN_PROGRESS')",
            (actor.organization_id,),
        ).fetchone()["cnt"]

        return {
            "properties_count": len(properties),
            "active_tenancies": active_tenancies,
            "total_active_beds": total_active_beds,
            "occupied_beds": occupied_beds,
            "available_beds": available_beds,
            "maintenance_beds": maintenance_beds,
            "occupancy_percentage": occupancy_pct,
            "rent_collected": str(rent_collected),
            "pending_dues": str(pending_dues),
            "security_deposits_held": str(deposits_held),
            "open_complaints": open_complaints,
            "properties": properties,
        }

    def get_financial_summary(self, actor: ActorContext) -> Dict[str, Any]:
        self._require_permission(actor, "reports:financial")
        overview = self.get_dashboard_overview(actor)
        by_method_rows = self.conn.execute(
            """SELECT payment_method, COUNT(*) AS count, COALESCE(SUM(CAST(amount AS REAL)), 0) AS total
               FROM payments
               WHERE organization_id = ? AND verification_status != 'REVERSED' AND payment_category = 'RENT'
               GROUP BY payment_method""",
            (actor.organization_id,),
        ).fetchall()
        return {
            "rent_collected": overview["rent_collected"],
            "pending_dues": overview["pending_dues"],
            "security_deposits_held": overview["security_deposits_held"],
            "by_payment_method": [
                {"method": r["payment_method"], "count": r["count"], "total": str(to_inr(f"{r['total']:.2f}"))}
                for r in by_method_rows
            ],
        }

    def get_occupancy_summary(self, actor: ActorContext) -> Dict[str, Any]:
        self._require_permission(actor, "property:read")
        overview = self.get_dashboard_overview(actor)
        return {
            "total_active_beds": overview["total_active_beds"],
            "occupied_beds": overview["occupied_beds"],
            "available_beds": overview["available_beds"],
            "maintenance_beds": overview["maintenance_beds"],
            "occupancy_percentage": overview["occupancy_percentage"],
            "properties": overview["properties"],
        }

    def list_audit_logs(self, actor: ActorContext, limit: int = 100) -> List[Dict[str, Any]]:
        self._require_permission(actor, "property:read")
        rows = self.conn.execute(
            """SELECT al.*, u.full_name AS actor_name, u.email AS actor_email
               FROM audit_logs al
               JOIN users u ON u.id = al.actor_user_id
               WHERE al.organization_id = ?
               ORDER BY al.created_at DESC
               LIMIT ?""",
            (actor.organization_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
