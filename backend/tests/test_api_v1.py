"""
PGteria Full-Stack REST API v1 Integration Tests
"""
import uuid
import unittest
from fastapi.testclient import TestClient

from app.api.v1 import router as v1_router
from app.main import app
from app.services.domain_engine import PGteriaServiceEngine


class TestPGteriaAPIv1(unittest.TestCase):
    def setUp(self) -> None:
        v1_router.engine = PGteriaServiceEngine(":memory:")
        self.client = TestClient(app)

    def test_healthcheck(self) -> None:
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "healthy")

    def test_full_end_to_end_api_lifecycle(self) -> None:
        # 1. Register Owner + Organization
        reg = self.client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Aryan Pardeshi",
                "email": "aryan@pgteria.in",
                "phone": "+919822001100",
                "password": "StrongPassword!2026",
                "org_name": "Sunrise PG Group",
                "city": "Pune",
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        session = reg.json()
        headers = {
            "Authorization": f"Bearer {session['access_token']}",
            "X-Organization-ID": session["organization"]["id"],
        }

        # 2. Verify /auth/me
        me = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["role"], "OWNER")

        # 3. Create 5-tier Property -> Building -> Floor -> Room -> Bed hierarchy
        prop = self.client.post(
            "/api/v1/properties",
            headers=headers,
            json={
                "code": "SR-KOT",
                "name": "Sunrise PG Kothrud",
                "address_line": "Plot 14, Paud Road",
                "locality": "Kothrud",
                "city": "Pune",
                "gender_policy": "MALE_ONLY",
            },
        )
        self.assertEqual(prop.status_code, 201, prop.text)
        prop_id = prop.json()["id"]

        bldg = self.client.post(
            f"/api/v1/properties/{prop_id}/buildings",
            headers=headers,
            json={"code": "BLD-A", "name": "Building A"},
        )
        self.assertEqual(bldg.status_code, 201)
        bldg_id = bldg.json()["id"]

        floor = self.client.post(
            f"/api/v1/buildings/{bldg_id}/floors",
            headers=headers,
            json={"floor_number": 1, "floor_name": "First Floor"},
        )
        self.assertEqual(floor.status_code, 201)
        floor_id = floor.json()["id"]

        room = self.client.post(
            f"/api/v1/floors/{floor_id}/rooms",
            headers=headers,
            json={
                "room_number": "101",
                "room_type": "DOUBLE",
                "target_capacity": 2,
                "monthly_rent": "9000.00",
                "security_deposit": "18000.00",
                "gender_policy": "MALE_ONLY",
                "facilities": ["WiFi", "AC"],
            },
        )
        self.assertEqual(room.status_code, 201)
        room_id = room.json()["id"]

        bed = self.client.post(
            f"/api/v1/rooms/{room_id}/beds",
            headers=headers,
            json={"bed_label": "Bed A", "status": "AVAILABLE"},
        )
        self.assertEqual(bed.status_code, 201)
        bed_id = bed.json()["id"]

        # 4. Create Tenant and execute Atomic Admission
        tenant = self.client.post(
            "/api/v1/tenants",
            headers=headers,
            json={
                "full_name": "Rohan Kulkarni",
                "phone": "+919000011111",
                "email": "rohan@example.in",
                "gender": "MALE",
                "permanent_address": "College Road, Nashik",
                "emergency_contact_name": "Suresh Kulkarni",
                "emergency_contact_phone": "+919000011112",
                "kyc_document_type": "AADHAAR",
                "kyc_document_ref": "XXXX-XXXX-1234",
            },
        )
        self.assertEqual(tenant.status_code, 201)
        tenant_id = tenant.json()["id"]

        adm = self.client.post(
            "/api/v1/admissions",
            headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "tenant_id": tenant_id,
                "bed_id": bed_id,
                "admission_date": "2026-12-01",
                "agreed_monthly_rent": "9000.00",
                "agreed_security_deposit": "18000.00",
            },
        )
        self.assertEqual(adm.status_code, 201, adm.text)
        adm_data = adm.json()

        # 5. Record Security Deposit & Partial Rent Payment
        dep_pmt = self.client.post(
            "/api/v1/payments",
            headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "tenancy_id": adm_data["tenancy_id"],
                "amount": "18000.00",
                "payment_date": "2026-12-01",
                "payment_method": "UPI",
                "payment_category": "SECURITY_DEPOSIT",
                "reference_number": "UPI-1001",
            },
        )
        self.assertEqual(dep_pmt.status_code, 201)

        rent_pmt = self.client.post(
            "/api/v1/payments",
            headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "tenancy_id": adm_data["tenancy_id"],
                "amount": "5000.00",
                "payment_date": "2026-12-02",
                "payment_method": "CASH",
                "payment_category": "RENT",
                "allocations": [{"obligation_id": adm_data["rent_obligation_id"], "amount": "5000.00"}],
            },
        )
        self.assertEqual(rent_pmt.status_code, 201)

        # Verify ledger & dashboard
        ledger = self.client.get(f"/api/v1/tenants/{tenant_id}/ledger", headers=headers)
        self.assertEqual(ledger.status_code, 200)
        self.assertEqual(ledger.json()["summary"]["outstanding_balance"], "4000.00")
        self.assertEqual(ledger.json()["summary"]["security_deposit_held"], "18000.00")

        dash = self.client.get("/api/v1/dashboard/overview", headers=headers)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.json()["occupied_beds"], 1)
        self.assertEqual(dash.json()["rent_collected"], "5000.00")

        # 6. Checkout tenancy & verify bed released
        chk = self.client.post(
            f"/api/v1/tenancies/{adm_data['tenancy_id']}/checkout",
            headers=headers,
            json={"checkout_date": "2026-12-10", "damage_deductions": "500.00"},
        )
        self.assertEqual(chk.status_code, 200)
        self.assertEqual(chk.json()["refundable_deposit_amount"], "13500.00")

        # 7. Logout revokes token
        out = self.client.post("/api/v1/auth/logout", headers=headers)
        self.assertEqual(out.status_code, 204)
        me_after = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me_after.status_code, 401)

    def test_demo_bootstrap_endpoint(self) -> None:
        res = self.client.post("/api/v1/auth/demo")
        self.assertEqual(res.status_code, 200, res.text)
        data = res.json()
        headers = {
            "Authorization": f"Bearer {data['access_token']}",
            "X-Organization-ID": data["organization"]["id"],
        }
        overview = self.client.get("/api/v1/dashboard/overview", headers=headers)
        self.assertEqual(overview.status_code, 200)
        self.assertGreaterEqual(overview.json()["properties_count"], 2)
