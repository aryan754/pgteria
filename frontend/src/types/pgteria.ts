export type RoleCode = 'OWNER' | 'PROPERTY_MANAGER' | 'STAFF' | 'ACCOUNTANT';
export type BedStatus = 'AVAILABLE' | 'OCCUPIED' | 'RESERVED' | 'MAINTENANCE' | 'INACTIVE';
export type RoomType = 'SINGLE' | 'DOUBLE' | 'TRIPLE' | 'FOUR_SHARING' | 'CUSTOM';
export type GenderPolicy = 'MALE_ONLY' | 'FEMALE_ONLY' | 'CO_ED';
export type TenantStatus = 'ACTIVE' | 'PENDING_ADMISSION' | 'NOTICE_PERIOD' | 'CHECKED_OUT' | 'INACTIVE';
export type PaymentMethod = 'CASH' | 'UPI' | 'BANK_TRANSFER' | 'OTHER';
export type PaymentCategory = 'RENT' | 'SECURITY_DEPOSIT' | 'MISCELLANEOUS';
export type ComplaintStatus = 'OPEN' | 'ASSIGNED' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED';
export type MealType = 'BREAKFAST' | 'LUNCH' | 'SNACKS' | 'DINNER';

export interface UserProfile {
  id: string;
  email: string;
  phone: string;
  full_name: string;
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  city: string;
}

export interface AuthSession {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_at: number;
  user: UserProfile;
  organization: OrganizationSummary;
  role: RoleCode;
  scoped_property_ids: string[];
  permissions: string[];
}

export interface BedDTO {
  id: string;
  room_id: string;
  bed_label: string;
  status: BedStatus;
  is_active?: boolean;
  occupant_name?: string | null;
  occupant_tenant_id?: string | null;
  tenancy_id?: string | null;
}

export interface RoomOccupancy {
  room_id: string;
  room_number: string;
  total_active_beds: number;
  occupied_beds: number;
  available_beds: number;
  maintenance_beds: number;
  reserved_beds: number;
  inactive_beds: number;
  occupancy_percentage: number;
}

export interface RoomDTO {
  id: string;
  floor_id: string;
  room_number: string;
  room_type: RoomType;
  target_capacity: number;
  monthly_rent: string;
  security_deposit: string;
  gender_policy: GenderPolicy;
  facilities: string[];
  status: string;
  occupancy?: RoomOccupancy;
  beds: BedDTO[];
}

export interface FloorDTO {
  id: string;
  building_id: string;
  floor_number: number;
  floor_name: string;
  rooms: RoomDTO[];
}

export interface BuildingDTO {
  id: string;
  property_id: string;
  code: string;
  name: string;
  floors?: FloorDTO[];
}

export interface PropertyDTO {
  id: string;
  organization_id: string;
  code: string;
  name: string;
  address_line: string;
  locality: string;
  city: string;
  gender_policy: GenderPolicy;
  status: string;
  total_active_beds: number;
  occupied_beds: number;
  available_beds: number;
  maintenance_beds: number;
  occupancy_percentage: number;
  buildings?: BuildingDTO[];
}

export interface TenantDTO {
  id: string;
  organization_id: string;
  full_name: string;
  phone: string;
  email?: string | null;
  gender: 'MALE' | 'FEMALE' | 'OTHER';
  permanent_address: string;
  emergency_contact_name: string;
  emergency_contact_phone: string;
  kyc_document_type: 'AADHAAR' | 'PAN' | 'PASSPORT' | 'DRIVING_LICENSE';
  kyc_document_ref: string;
  status: TenantStatus;
  active_tenancy_id?: string | null;
  active_property_id?: string | null;
  active_bed_id?: string | null;
  agreed_monthly_rent?: string | null;
  agreed_security_deposit?: string | null;
  admission_date?: string | null;
  property_name?: string | null;
  room_number?: string | null;
  bed_label?: string | null;
}

export interface TenancyDTO {
  id: string;
  tenant_id: string;
  tenant_name: string;
  tenant_phone: string;
  property_id: string;
  property_name: string;
  building_name: string;
  floor_name: string;
  room_id: string;
  room_number: string;
  bed_id: string;
  bed_label: string;
  admission_date: string;
  actual_checkout_date?: string | null;
  agreed_monthly_rent: string;
  agreed_security_deposit: string;
  status: 'ACTIVE' | 'NOTICE_PERIOD' | 'CHECKED_OUT';
}

export interface RentObligationDTO {
  id: string;
  tenancy_id: string;
  tenant_id: string;
  tenant_name?: string;
  property_id: string;
  property_name?: string;
  billing_period_start: string;
  billing_period_end: string;
  due_date: string;
  category: string;
  amount_due: string;
  amount_allocated: string;
  balance_remaining?: string;
  status: 'PENDING' | 'PARTIAL' | 'PAID' | 'WAIVED';
}

export interface PaymentDTO {
  id: string;
  tenant_id: string;
  tenant_name?: string;
  tenancy_id: string;
  property_id: string;
  property_name?: string;
  receipt_number: string;
  amount: string;
  currency: string;
  payment_date: string;
  payment_method: PaymentMethod;
  payment_category: PaymentCategory;
  reference_number?: string | null;
  verification_status: 'RECORDED' | 'VERIFIED' | 'REVERSED';
  notes?: string | null;
  created_at: string;
}

export interface TenantLedgerDTO {
  tenant: TenantDTO;
  tenancies: TenancyDTO[];
  obligations: RentObligationDTO[];
  payments: PaymentDTO[];
  security_deposits: Array<{
    id: string;
    tenancy_id: string;
    agreed_amount: string;
    collected_amount: string;
    deducted_amount: string;
    refunded_amount: string;
    status: string;
  }>;
  adjustments: Array<{
    id: string;
    entry_type: string;
    amount: string;
    reason: string;
    created_at: string;
  }>;
  summary: {
    total_rent_due: string;
    total_rent_paid: string;
    total_rent_allocated: string;
    outstanding_balance: string;
    security_deposit_held: string;
  };
}

export interface FoodMenuDTO {
  id: string;
  property_id: string;
  property_name: string;
  menu_date: string;
  meal_type: MealType;
  items_description: string;
  is_published: boolean;
}

export interface AnnouncementDTO {
  id: string;
  property_id: string;
  property_name: string;
  title: string;
  description: string;
  published_at: string;
  expires_at?: string | null;
  author_name: string;
}

export interface ComplaintDTO {
  id: string;
  property_id: string;
  property_name: string;
  room_id: string;
  room_number: string;
  tenant_id: string;
  tenant_name: string;
  ticket_code: string;
  category: string;
  priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT';
  description: string;
  status: ComplaintStatus;
  resolution_notes?: string | null;
  created_at: string;
}

export interface DashboardOverviewDTO {
  properties_count: number;
  active_tenancies: number;
  total_active_beds: number;
  occupied_beds: number;
  available_beds: number;
  maintenance_beds: number;
  occupancy_percentage: number;
  rent_collected: string;
  pending_dues: string;
  security_deposits_held: string;
  open_complaints: number;
  properties: PropertyDTO[];
}

export interface OrgMemberDTO {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  phone: string;
  role_code: RoleCode;
  scoped_property_ids: string[];
  is_active: boolean;
  created_at: string;
}

export interface AuditLogDTO {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  actor_name: string;
  actor_email: string;
  before_state?: string | null;
  after_state?: string | null;
  created_at: string;
}
