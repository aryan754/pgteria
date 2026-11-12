import { z } from 'zod';

export const AdmissionFormSchema = z.object({
  property_id: z.string().uuid(),
  building_id: z.string().uuid(),
  floor_id: z.string().uuid(),
  room_id: z.string().uuid(),
  bed_id: z.string().uuid(),
  full_name: z.string().min(2, 'Full name is required'),
  phone: z.string().regex(/^\+?[0-9]{10,14}$/, 'Valid phone number required'),
  email: z.string().email().optional().or(z.literal('')),
  gender: z.enum(['MALE', 'FEMALE', 'OTHER']),
  permanent_address: z.string().min(5, 'Permanent address is required'),
  emergency_contact_name: z.string().min(2),
  emergency_contact_phone: z.string().min(10),
  kyc_document_type: z.enum(['AADHAAR', 'PAN', 'PASSPORT', 'DRIVING_LICENSE']),
  kyc_document_ref: z.string().min(4),
  admission_date: z.string(),
  agreed_monthly_rent: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Must be a valid INR decimal'),
  agreed_security_deposit: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Must be a valid INR decimal'),
});

export const PaymentFormSchema = z.object({
  tenancy_id: z.string().uuid(),
  amount: z.string().regex(/^\d+(\.\d{1,2})?$/, 'Valid INR amount required'),
  payment_date: z.string(),
  payment_method: z.enum(['CASH', 'UPI', 'BANK_TRANSFER', 'OTHER']),
  payment_category: z.enum(['RENT', 'SECURITY_DEPOSIT', 'MISCELLANEOUS']),
  reference_number: z.string().optional(),
  notes: z.string().optional(),
});
