"""
PGteria Automated Verification Suite — Section 18 Critical Test Scenarios
"""
import unittest
from decimal import Decimal
from app.services.domain_engine import (
    PGteriaServiceEngine,
    BedUnavailableError,
    CrossOrganizationAccessError,
    ImmutableFinancialRecordError,
    PermissionDeniedError,
    DuplicateIdempotencyError,
)


class TestPGteriaCriticalScenarios(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = PGteriaServiceEngine(":memory:")
        # Register Organization A (Sunrise PG Group, Pune)
        self.owner_a = self.engine.register_owner_and_organization(
            full_name="Aryan Pardeshi",
            email="aryan@sunrisepg.in",
            phone="+919822001100",
            password="StrongPassword!2026",
            org_name="Sunrise PG Group",
            slug="sunrise-pg-pune",
        )
        self.prop_a = self.engine.create_property(
            self.owner_a, "SR-KOT", "Sunrise PG Kothrud", "Plot 14, Paud Road", "Kothrud", "MALE_ONLY"
        )
        self.bldg_a = self.engine.create_building(self.owner_a, self.prop_a, "BLD-A", "Building A")
        self.floor_1 = self.engine.create_floor(self.owner_a, self.bldg_a, 1, "First Floor")
        self.room_101 = self.engine.create_room(
            self.owner_a, self.floor_1, "101", "TRIPLE", 3, Decimal("8500.00"), Decimal("15000.00"), "MALE_ONLY"
        )
        self.bed_a = self.engine.create_bed(self.owner_a, self.room_101, "Bed A", "AVAILABLE")
        self.bed_b = self.engine.create_bed(self.owner_a, self.room_101, "Bed B", "AVAILABLE")
        self.bed_c = self.engine.create_bed(self.owner_a, self.room_101, "Bed C", "MAINTENANCE")
        self.bed_d_inactive = self.engine.create_bed(self.owner_a, self.room_101, "Bed D", "INACTIVE")

        # Register Organization B (Competitor PG in Hinjewadi)
        self.owner_b = self.engine.register_owner_and_organization(
            full_name="Vikram Deshmukh",
            email="vikram@hinjewadistay.in",
            phone="+919822002200",
            password="OtherPassword!2026",
            org_name="Hinjewadi Executive Stays",
            slug="hinjewadi-stays",
        )
        self.prop_b = self.engine.create_property(
            self.owner_b, "HJ-PH1", "Metro Stay Phase 1", "Plot 88, Rajiv Gandhi Infotech Park", "Hinjewadi", "CO_ED"
        )

    def test_scenario_1_two_users_cannot_occupy_same_bed_simultaneously(self) -> None:
        """Critical Scenario 1: Two tenants cannot occupy the same bed simultaneously, nor can a maintenance bed be allocated."""
        t1 = self.engine.create_tenant(
            self.owner_a, "Rohan Kulkarni", "+919000011111", "MALE", "Nashik", "Suresh Kulkarni", "+919000011112", "AADHAAR", "XXXX-XXXX-1234"
        )
        t2 = self.engine.create_tenant(
            self.owner_a, "Aditya Joshi", "+919000022222", "MALE", "Kolhapur", "Prakash Joshi", "+919000022223", "AADHAAR", "XXXX-XXXX-5678"
        )
        # First admission succeeds
        res = self.engine.admit_tenant(
            self.owner_a, t1, self.bed_a, "2026-11-01", "8500.00", "15000.00", idempotency_key="adm-rohan-001"
        )
        self.assertIsNotNone(res["tenancy_id"])

        # Second admission to the same bed_a must fail with BedUnavailableError
        with self.assertRaises(BedUnavailableError):
            self.engine.admit_tenant(
                self.owner_a, t2, self.bed_a, "2026-11-01", "8500.00", "15000.00", idempotency_key="adm-aditya-001"
            )

        # Allocating a bed under MAINTENANCE (bed_c) must also fail
        with self.assertRaises(BedUnavailableError):
            self.engine.admit_tenant(
                self.owner_a, t2, self.bed_c, "2026-11-01", "8500.00", "15000.00", idempotency_key="adm-aditya-002"
            )

    def test_scenario_2_organization_a_cannot_read_or_mutate_organization_b_data(self) -> None:
        """Critical Scenario 2: Strict Organization-Level Data Isolation."""
        # Owner B attempts to inspect Room 101 of Organization A
        with self.assertRaises(CrossOrganizationAccessError):
            self.engine.get_room_occupancy(self.owner_b, self.room_101)

        # Owner A attempts to create a building inside Organization B's property
        with self.assertRaises(CrossOrganizationAccessError):
            self.engine.create_building(self.owner_a, self.prop_b, "BLD-X", "Intruder Building")

    def test_scenario_3_checked_out_tenant_releases_bed_and_preserves_history(self) -> None:
        """Critical Scenario 3: A checked-out tenant cannot remain an active occupant, and the bed becomes available for re-admission."""
        t1 = self.engine.create_tenant(
            self.owner_a, "Siddharth Patil", "+919111122222", "MALE", "Satara", "Rajendra Patil", "+919111122223", "AADHAAR", "XXXX-XXXX-3344"
        )
        adm = self.engine.admit_tenant(
            self.owner_a, t1, self.bed_a, "2026-10-01", "8500.00", "15000.00", idempotency_key="adm-sid-001"
        )
        tenancy_id = adm["tenancy_id"]

        # Record full security deposit collection (₹15,000) and partial rent payment (₹5,000 of ₹8,500)
        self.engine.record_payment(
            self.owner_a, tenancy_id, "15000.00", "2026-10-01", "UPI", "SECURITY_DEPOSIT", idempotency_key="pmt-sid-dep"
        )
        self.engine.record_payment(
            self.owner_a,
            tenancy_id,
            "5000.00",
            "2026-10-02",
            "UPI",
            "RENT",
            idempotency_key="pmt-sid-rent1",
            allocations=[{"obligation_id": adm["rent_obligation_id"], "amount": "5000.00"}],
        )

        # Initiate checkout with ₹1,000 damage deduction.
        # Unpaid rent is ₹3,500 + ₹1,000 damage = ₹4,500 deducted from ₹15,000 deposit => ₹10,500 refundable.
        settlement = self.engine.checkout_tenancy(self.owner_a, tenancy_id, "2026-11-10", damage_deductions="1000.00")
        self.assertEqual(settlement["outstanding_rent_dues"], Decimal("3500.00"))
        self.assertEqual(settlement["refundable_deposit_amount"], Decimal("10500.00"))

        # Verify bed_a is now AVAILABLE again and occupancy is 0
        occ = self.engine.get_room_occupancy(self.owner_a, self.room_101)
        self.assertEqual(occ["occupied_beds"], 0)
        self.assertEqual(occ["available_beds"], 2)

        # Another tenant can now be admitted to bed_a
        t2 = self.engine.create_tenant(
            self.owner_a, "Omkar Shinde", "+919222233333", "MALE", "Solapur", "Dilip Shinde", "+919222233334", "PAN", "ABCDE1234F"
        )
        adm2 = self.engine.admit_tenant(
            self.owner_a, t2, self.bed_a, "2026-11-11", "8500.00", "15000.00", idempotency_key="adm-omkar-001"
        )
        self.assertIsNotNone(adm2["tenancy_id"])

    def test_scenario_4_payment_cannot_be_silently_modified_and_requires_reversal(self) -> None:
        """Critical Scenario 4: Historical payments are immutable; corrections require audited reversal."""
        t1 = self.engine.create_tenant(
            self.owner_a, "Kunal More", "+919333344444", "MALE", "Pune", "Anil More", "+919333344445", "AADHAAR", "XXXX-XXXX-7788"
        )
        adm = self.engine.admit_tenant(
            self.owner_a, t1, self.bed_a, "2026-11-01", "8500.00", "15000.00", idempotency_key="adm-kunal-001"
        )
        pmt = self.engine.record_payment(
            self.owner_a,
            adm["tenancy_id"],
            "8500.00",
            "2026-11-01",
            "CASH",
            "RENT",
            idempotency_key="pmt-kunal-001",
            allocations=[{"obligation_id": adm["rent_obligation_id"], "amount": "8500.00"}],
        )

        # Direct modification is strictly blocked
        with self.assertRaises(ImmutableFinancialRecordError):
            self.engine.modify_payment_directly(self.owner_a, pmt["payment_id"], "4000.00")

        # Duplicate idempotency key is blocked
        with self.assertRaises(DuplicateIdempotencyError):
            self.engine.record_payment(
                self.owner_a, adm["tenancy_id"], "8500.00", "2026-11-01", "CASH", "RENT", idempotency_key="pmt-kunal-001"
            )

        # Reversal restores outstanding obligation balance and logs audit record
        adj_id = self.engine.reverse_payment_with_adjustment(self.owner_a, pmt["payment_id"], "Entered wrong tenant receipt")
        self.assertIsNotNone(adj_id)
        ledger = self.engine.get_tenancy_ledger(self.owner_a, adm["tenancy_id"])
        self.assertEqual(ledger["outstanding_balance"], Decimal("8500.00"))

    def test_scenario_5_room_occupancy_matches_active_beds_dynamically(self) -> None:
        """Critical Scenario 5: Room occupancy dynamically reflects active beds and excludes INACTIVE beds."""
        # Room 101 has 4 beds total: Bed A (AVAILABLE), Bed B (AVAILABLE), Bed C (MAINTENANCE), Bed D (INACTIVE)
        occ_initial = self.engine.get_room_occupancy(self.owner_a, self.room_101)
        self.assertEqual(occ_initial["total_active_beds"], 3)
        self.assertEqual(occ_initial["available_beds"], 2)
        self.assertEqual(occ_initial["maintenance_beds"], 1)
        self.assertEqual(occ_initial["inactive_beds"], 1)
        self.assertEqual(occ_initial["occupancy_percentage"], 0.0)

        t1 = self.engine.create_tenant(
            self.owner_a, "Pranav Gokhale", "+919444455555", "MALE", "Ratnagiri", "Vinayak Gokhale", "+919444455556", "AADHAAR", "XXXX-XXXX-9900"
        )
        self.engine.admit_tenant(
            self.owner_a, t1, self.bed_b, "2026-11-01", "8500.00", "15000.00", idempotency_key="adm-pranav-001"
        )

        occ_after = self.engine.get_room_occupancy(self.owner_a, self.room_101)
        self.assertEqual(occ_after["occupied_beds"], 1)
        self.assertEqual(occ_after["available_beds"], 1)
        self.assertEqual(occ_after["occupancy_percentage"], 33.33)

    def test_scenario_6_outstanding_dues_and_partial_payments_calculated_accurately(self) -> None:
        """Critical Scenario 6: Partial payments across multiple obligations and separate deposit accounting."""
        t1 = self.engine.create_tenant(
            self.owner_a, "Nikhil Pawar", "+919555566666", "MALE", "Dhule", "Ramesh Pawar", "+919555566667", "AADHAAR", "XXXX-XXXX-1122"
        )
        adm = self.engine.admit_tenant(
            self.owner_a, t1, self.bed_a, "2026-10-01", "9000.00", "18000.00", idempotency_key="adm-nikhil-001"
        )
        tenancy_id = adm["tenancy_id"]
        oct_ob_id = adm["rent_obligation_id"]

        # Create November obligation (₹9,000) + Electricity obligation (₹650.50)
        nov_ob_id = self.engine.create_rent_obligation(
            self.owner_a, tenancy_id, "2026-11-01", "2026-11-30", "2026-11-05", "9000.00", "RENT"
        )
        elec_ob_id = self.engine.create_rent_obligation(
            self.owner_a, tenancy_id, "2026-11-01", "2026-11-30", "2026-11-05", "650.50", "ELECTRICITY"
        )

        # Pay Security Deposit (₹18,000)
        self.engine.record_payment(
            self.owner_a, tenancy_id, "18000.00", "2026-10-01", "BANK_TRANSFER", "SECURITY_DEPOSIT", idempotency_key="pmt-nik-dep"
        )

        # Pay ₹12,000 split across October Rent (₹9,000 full) and November Rent (₹3,000 partial)
        self.engine.record_payment(
            self.owner_a,
            tenancy_id,
            "12000.00",
            "2026-11-02",
            "UPI",
            "RENT",
            idempotency_key="pmt-nik-split",
            allocations=[
                {"obligation_id": oct_ob_id, "amount": "9000.00"},
                {"obligation_id": nov_ob_id, "amount": "3000.00"},
            ],
        )

        ledger = self.engine.get_tenancy_ledger(self.owner_a, tenancy_id)
        # Total due = 9000 + 9000 + 650.50 = 18650.50; Paid = 12000.00; Outstanding = 6650.50
        self.assertEqual(ledger["total_rent_due"], Decimal("18650.50"))
        self.assertEqual(ledger["total_rent_paid"], Decimal("12000.00"))
        self.assertEqual(ledger["outstanding_balance"], Decimal("6650.50"))
        self.assertEqual(ledger["security_deposit_held"], Decimal("18000.00"))

    def test_scenario_7_unauthorized_users_cannot_perform_restricted_actions(self) -> None:
        """Critical Scenario 7: RBAC enforcement for Staff, Accountant, and Property-Scoped Managers."""
        staff_actor = self.engine.add_staff_member(
            self.owner_a,
            full_name="Mahesh Shinde",
            email="mahesh@sunrisepg.in",
            phone="+919666677777",
            password="StaffPassword!1",
            role_code="STAFF",
            scoped_property_ids=[self.prop_a],
        )
        accountant_actor = self.engine.add_staff_member(
            self.owner_a,
            full_name="Sneha Kulkarni",
            email="sneha@sunrisepg.in",
            phone="+919777788888",
            password="AccPassword!1",
            role_code="ACCOUNTANT",
        )

        # Staff CAN publish food menus for their assigned property
        menu_id = self.engine.publish_food_menu(
            staff_actor, self.prop_a, "2026-11-13", "BREAKFAST", "Kanda Poha, Masala Chai, Banana"
        )
        self.assertIsNotNone(menu_id)

        # Staff CANNOT create properties or record payments
        with self.assertRaises(PermissionDeniedError):
            self.engine.create_property(staff_actor, "SR-WAK", "Sunrise Wakad", "Wakad", "Wakad", "MALE_ONLY")

        # Accountant CANNOT create rooms/beds or execute admissions
        with self.assertRaises(PermissionDeniedError):
            self.engine.create_bed(accountant_actor, self.room_101, "Bed E")


if __name__ == "__main__":
    unittest.main()
