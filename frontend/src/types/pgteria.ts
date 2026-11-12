export type RoleCode = 'OWNER' | 'PROPERTY_MANAGER' | 'STAFF' | 'ACCOUNTANT';
export type BedStatus = 'AVAILABLE' | 'OCCUPIED' | 'RESERVED' | 'MAINTENANCE' | 'INACTIVE';
export type RoomType = 'SINGLE' | 'DOUBLE' | 'TRIPLE' | 'FOUR_SHARING' | 'CUSTOM';
export type GenderPolicy = 'MALE_ONLY' | 'FEMALE_ONLY' | 'CO_ED';
export type TenantStatus = 'ACTIVE' | 'PENDING_ADMISSION' | 'NOTICE_PERIOD' | 'CHECKED_OUT' | 'INACTIVE';
export type PaymentMethod = 'CASH' | 'UPI' | 'BANK_TRANSFER' | 'OTHER';
export type PaymentCategory = 'RENT' | 'SECURITY_DEPOSIT' | 'MISCELLANEOUS';
export type ComplaintStatus = 'OPEN' | 'ASSIGNED' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED';

export interface BedDTO {
  id: string;
  room_id: string;
  bed_label: string;
  status: BedStatus;
  occupant_name?: string;
  tenancy_id?: string;
}

export interface RoomDTO {
  id: string;
  floor_id: string;
  room_number: string;
  room_type: RoomType;
  monthly_rent: string;
  security_deposit: string;
  gender_policy: GenderPolicy;
  facilities: string[];
  beds: BedDTO[];
}
