'use client';

import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BedDouble, FileText, LogOut, Search, UserPlus } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { Modal } from '@/components/Modal';
import { StatusBadge } from '@/components/StatusBadge';
import { apiRequest, newIdempotencyKey } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatDate, formatINR, todayISO } from '@/lib/format';
import type { PropertyDTO, TenantDTO, TenantLedgerDTO } from '@/types/pgteria';

interface AvailableBedOption {
  bed_id: string;
  label: string;
  monthly_rent: string;
  security_deposit: string;
  gender_policy: string;
}

export default function TenantsPage() {
  const { session, hasPermission } = useAuth();
  const qc = useQueryClient();
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showCreateModal, setShowCreateModal] = useState(false);
  const [tenantForm, setTenantForm] = useState({
    full_name: '',
    phone: '',
    email: '',
    gender: 'MALE',
    permanent_address: '',
    emergency_contact_name: '',
    emergency_contact_phone: '',
    kyc_document_type: 'AADHAAR',
    kyc_document_ref: '',
  });

  const [admitTenantTarget, setAdmitTenantTarget] = useState<TenantDTO | null>(null);
  const [admitForm, setAdmitForm] = useState({
    property_id: '',
    bed_id: '',
    admission_date: todayISO(),
    agreed_monthly_rent: '',
    agreed_security_deposit: '',
  });

  const [ledgerTenantId, setLedgerTenantId] = useState<string | null>(null);
  const [checkoutTarget, setCheckoutTarget] = useState<TenantDTO | null>(null);
  const [checkoutForm, setCheckoutForm] = useState({
    checkout_date: todayISO(),
    damage_deductions: '0.00',
  });

  const { data: tenantsRes, isLoading } = useQuery({
    queryKey: ['tenants', statusFilter],
    queryFn: () => {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : '';
      return apiRequest<{ items: TenantDTO[] }>(`/tenants${qs}`);
    },
    enabled: Boolean(session),
  });

  const { data: propsRes } = useQuery({
    queryKey: ['properties'],
    queryFn: () => apiRequest<{ items: PropertyDTO[] }>('/properties'),
    enabled: Boolean(session),
  });

  const { data: selectedPropHierarchy } = useQuery({
    queryKey: ['property-hierarchy', admitForm.property_id],
    queryFn: () => apiRequest<PropertyDTO>(`/properties/${admitForm.property_id}?include_hierarchy=true`),
    enabled: Boolean(admitForm.property_id),
  });

  const { data: ledgerData, isLoading: loadingLedger } = useQuery({
    queryKey: ['tenant-ledger', ledgerTenantId],
    queryFn: () => apiRequest<TenantLedgerDTO>(`/tenants/${ledgerTenantId}/ledger`),
    enabled: Boolean(ledgerTenantId),
  });

  const availableBeds = useMemo<AvailableBedOption[]>(() => {
    if (!selectedPropHierarchy?.buildings) return [];
    const opts: AvailableBedOption[] = [];
    for (const b of selectedPropHierarchy.buildings) {
      for (const f of b.floors ?? []) {
        for (const r of f.rooms ?? []) {
          for (const bed of r.beds ?? []) {
            if (bed.status === 'AVAILABLE') {
              opts.push({
                bed_id: bed.id,
                label: `${b.name} / ${f.floor_name} / Room ${r.room_number} / ${bed.bed_label} (${r.room_type})`,
                monthly_rent: r.monthly_rent,
                security_deposit: r.security_deposit,
                gender_policy: selectedPropHierarchy.gender_policy,
              });
            }
          }
        }
      }
    }
    return opts;
  }, [selectedPropHierarchy]);

  const tenants = useMemo(() => {
    const list = tenantsRes?.items ?? [];
    if (!search.trim()) return list;
    const q = search.trim().toLowerCase();
    return list.filter(
      (t) =>
        t.full_name.toLowerCase().includes(q) ||
        t.phone.toLowerCase().includes(q) ||
        (t.email || '').toLowerCase().includes(q)
    );
  }, [tenantsRes, search]);

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['tenants'] });
    qc.invalidateQueries({ queryKey: ['tenancies'] });
    qc.invalidateQueries({ queryKey: ['property-hierarchy'] });
    qc.invalidateQueries({ queryKey: ['properties'] });
    qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
    qc.invalidateQueries({ queryKey: ['obligations'] });
    qc.invalidateQueries({ queryKey: ['tenant-ledger'] });
  };

  const createTenantMut = useMutation({
    mutationFn: () =>
      apiRequest<TenantDTO>('/tenants', {
        method: 'POST',
        body: JSON.stringify(tenantForm),
      }),
    onSuccess: () => {
      setShowCreateModal(false);
      setTenantForm({
        full_name: '',
        phone: '',
        email: '',
        gender: 'MALE',
        permanent_address: '',
        emergency_contact_name: '',
        emergency_contact_phone: '',
        kyc_document_type: 'AADHAAR',
        kyc_document_ref: '',
      });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const admitMut = useMutation({
    mutationFn: () =>
      apiRequest('/admissions', {
        method: 'POST',
        idempotencyKey: newIdempotencyKey(),
        body: JSON.stringify({
          tenant_id: admitTenantTarget?.id,
          bed_id: admitForm.bed_id,
          admission_date: admitForm.admission_date,
          agreed_monthly_rent: admitForm.agreed_monthly_rent,
          agreed_security_deposit: admitForm.agreed_security_deposit,
        }),
      }),
    onSuccess: () => {
      setAdmitTenantTarget(null);
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const checkoutMut = useMutation({
    mutationFn: () =>
      apiRequest<{
        checkout_id: string;
        outstanding_rent_dues: string;
        damage_deductions: string;
        security_deposit_held: string;
        refundable_deposit_amount: string;
        additional_payable_by_tenant: string;
      }>(`/tenancies/${checkoutTarget?.active_tenancy_id}/checkout`, {
        method: 'POST',
        body: JSON.stringify(checkoutForm),
      }),
    onSuccess: () => {
      setCheckoutTarget(null);
      setCheckoutForm({ checkout_date: todayISO(), damage_deductions: '0.00' });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const openAdmitModal = (tenant: TenantDTO) => {
    const firstPropId = propsRes?.items?.[0]?.id ?? '';
    setAdmitForm({
      property_id: firstPropId,
      bed_id: '',
      admission_date: todayISO(),
      agreed_monthly_rent: '8500.00',
      agreed_security_deposit: '15000.00',
    });
    setAdmitTenantTarget(tenant);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Tenants & Admissions</h1>
            <p className="text-sm text-slate-500">
              KYC onboarding, transactional bed admissions, INR ledgers, and atomic checkouts.
            </p>
          </div>
          {hasPermission('tenant:write') && (
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <UserPlus className="h-4 w-4" />
              Register Tenant
            </button>
          )}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMsg}
          </div>
        )}

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by tenant name, phone, or email..."
              className="w-full rounded-xl border border-slate-200 bg-white pl-10 pr-4 py-2 text-sm focus:border-blue-500 focus:outline-none"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="ACTIVE">ACTIVE</option>
            <option value="PENDING_ADMISSION">PENDING ADMISSION</option>
            <option value="CHECKED_OUT">CHECKED OUT</option>
          </select>
        </div>

        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Tenant</th>
                  <th className="px-5 py-3.5">KYC</th>
                  <th className="px-5 py-3.5">Assigned Bed</th>
                  <th className="px-5 py-3.5">Monthly Rent</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {isLoading && (
                  <tr>
                    <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                      Loading tenants...
                    </td>
                  </tr>
                )}
                {!isLoading && tenants.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-5 py-8 text-center text-slate-500">
                      No matching tenants found.
                    </td>
                  </tr>
                )}
                {tenants.map((t) => (
                  <tr key={t.id} className="hover:bg-slate-50/70">
                    <td className="px-5 py-4">
                      <div className="font-semibold text-slate-900">{t.full_name}</div>
                      <div className="text-xs text-slate-500">
                        {t.phone} • {t.gender}
                      </div>
                    </td>
                    <td className="px-5 py-4 text-xs text-slate-600">
                      <div>{t.kyc_document_type}</div>
                      <div className="font-mono text-slate-500">{t.kyc_document_ref}</div>
                    </td>
                    <td className="px-5 py-4 text-xs">
                      {t.property_name ? (
                        <div>
                          <div className="font-medium text-slate-900">{t.property_name}</div>
                          <div className="text-slate-500">
                            Room {t.room_number} • {t.bed_label}
                          </div>
                        </div>
                      ) : (
                        <span className="text-slate-400">Not allocated</span>
                      )}
                    </td>
                    <td className="px-5 py-4 font-medium text-slate-900">
                      {t.agreed_monthly_rent ? formatINR(t.agreed_monthly_rent) : '—'}
                    </td>
                    <td className="px-5 py-4">
                      <StatusBadge value={t.status} />
                    </td>
                    <td className="px-5 py-4 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setLedgerTenantId(t.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <FileText className="h-3.5 w-3.5" />
                          Ledger
                        </button>
                        {t.status !== 'ACTIVE' && hasPermission('admission:execute') && (
                          <button
                            type="button"
                            onClick={() => openAdmitModal(t)}
                            className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                          >
                            <BedDouble className="h-3.5 w-3.5" />
                            Admit
                          </button>
                        )}
                        {t.status === 'ACTIVE' && t.active_tenancy_id && hasPermission('checkout:execute') && (
                          <button
                            type="button"
                            onClick={() => setCheckoutTarget(t)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            <LogOut className="h-3.5 w-3.5" />
                            Checkout
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <Modal open={showCreateModal} title="Register New Tenant" onClose={() => setShowCreateModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createTenantMut.mutate();
            }}
            className="grid grid-cols-1 gap-3 sm:grid-cols-2"
          >
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Full Name</label>
              <input
                required
                value={tenantForm.full_name}
                onChange={(e) => setTenantForm({ ...tenantForm, full_name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Phone</label>
              <input
                required
                value={tenantForm.phone}
                onChange={(e) => setTenantForm({ ...tenantForm, phone: e.target.value })}
                placeholder="+919800011111"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Gender</label>
              <select
                value={tenantForm.gender}
                onChange={(e) => setTenantForm({ ...tenantForm, gender: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="MALE">MALE</option>
                <option value="FEMALE">FEMALE</option>
                <option value="OTHER">OTHER</option>
              </select>
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Email (optional)</label>
              <input
                type="email"
                value={tenantForm.email}
                onChange={(e) => setTenantForm({ ...tenantForm, email: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium text-slate-700">Permanent Address</label>
              <input
                required
                value={tenantForm.permanent_address}
                onChange={(e) => setTenantForm({ ...tenantForm, permanent_address: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Emergency Contact Name</label>
              <input
                required
                value={tenantForm.emergency_contact_name}
                onChange={(e) => setTenantForm({ ...tenantForm, emergency_contact_name: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Emergency Contact Phone</label>
              <input
                required
                value={tenantForm.emergency_contact_phone}
                onChange={(e) => setTenantForm({ ...tenantForm, emergency_contact_phone: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">KYC Document Type</label>
              <select
                value={tenantForm.kyc_document_type}
                onChange={(e) => setTenantForm({ ...tenantForm, kyc_document_type: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="AADHAAR">AADHAAR</option>
                <option value="PAN">PAN</option>
                <option value="PASSPORT">PASSPORT</option>
                <option value="DRIVING_LICENSE">DRIVING_LICENSE</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">KYC Reference</label>
              <input
                required
                value={tenantForm.kyc_document_ref}
                onChange={(e) => setTenantForm({ ...tenantForm, kyc_document_ref: e.target.value })}
                placeholder="XXXX-XXXX-1234"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="sm:col-span-2 pt-2">
              <button
                type="submit"
                disabled={createTenantMut.isPending}
                className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
              >
                Save Tenant Profile
              </button>
            </div>
          </form>
        </Modal>

        <Modal
          open={Boolean(admitTenantTarget)}
          title={`Admit Tenant: ${admitTenantTarget?.full_name ?? ''}`}
          onClose={() => setAdmitTenantTarget(null)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              admitMut.mutate();
            }}
            className="space-y-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">Property</label>
              <select
                required
                value={admitForm.property_id}
                onChange={(e) => setAdmitForm({ ...admitForm, property_id: e.target.value, bed_id: '' })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select Property</option>
                {(propsRes?.items ?? []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.gender_policy}) — {p.available_beds} beds available
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700">Available Bed</label>
              <select
                required
                value={admitForm.bed_id}
                onChange={(e) => {
                  const chosen = availableBeds.find((b) => b.bed_id === e.target.value);
                  setAdmitForm({
                    ...admitForm,
                    bed_id: e.target.value,
                    agreed_monthly_rent: chosen ? chosen.monthly_rent : admitForm.agreed_monthly_rent,
                    agreed_security_deposit: chosen ? chosen.security_deposit : admitForm.agreed_security_deposit,
                  });
                }}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select an AVAILABLE bed</option>
                {availableBeds.map((b) => (
                  <option key={b.bed_id} value={b.bed_id}>
                    {b.label} — {formatINR(b.monthly_rent)}/mo
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Admission Date</label>
                <input
                  type="date"
                  required
                  value={admitForm.admission_date}
                  onChange={(e) => setAdmitForm({ ...admitForm, admission_date: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Monthly Rent (INR)</label>
                <input
                  required
                  value={admitForm.agreed_monthly_rent}
                  onChange={(e) => setAdmitForm({ ...admitForm, agreed_monthly_rent: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Deposit (INR)</label>
                <input
                  required
                  value={admitForm.agreed_security_deposit}
                  onChange={(e) => setAdmitForm({ ...admitForm, agreed_security_deposit: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={admitMut.isPending}
              className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Confirm Atomic Admission & Allocate Bed
            </button>
          </form>
        </Modal>

        <Modal
          open={Boolean(checkoutTarget)}
          title={`Checkout Settlement: ${checkoutTarget?.full_name ?? ''}`}
          onClose={() => setCheckoutTarget(null)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              checkoutMut.mutate();
            }}
            className="space-y-4"
          >
            <p className="text-xs text-slate-600">
              Checking out atomically computes outstanding rent dues, deducts any damages from the held security deposit, closes the tenancy, and releases the bed back to AVAILABLE.
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Checkout Date</label>
                <input
                  type="date"
                  required
                  value={checkoutForm.checkout_date}
                  onChange={(e) => setCheckoutForm({ ...checkoutForm, checkout_date: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Damage Deductions (INR)</label>
                <input
                  required
                  value={checkoutForm.damage_deductions}
                  onChange={(e) => setCheckoutForm({ ...checkoutForm, damage_deductions: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={checkoutMut.isPending}
              className="w-full rounded-xl bg-rose-600 py-2.5 text-sm font-semibold text-white hover:bg-rose-700"
            >
              Complete Checkout & Release Bed
            </button>
          </form>
        </Modal>

        <Modal
          open={Boolean(ledgerTenantId)}
          title="Tenant Financial Ledger"
          onClose={() => setLedgerTenantId(null)}
          maxWidthClass="max-w-3xl"
        >
          {loadingLedger && <div className="text-sm text-slate-500">Loading ledger...</div>}
          {ledgerData && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-4">
                <div>
                  <h4 className="font-bold text-slate-900">{ledgerData.tenant.full_name}</h4>
                  <p className="text-xs text-slate-500">{ledgerData.tenant.phone}</p>
                </div>
                <StatusBadge value={ledgerData.tenant.status} />
              </div>

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 p-3">
                  <div className="text-[11px] text-slate-500">Total Rent Due</div>
                  <div className="mt-1 font-bold text-slate-900">{formatINR(ledgerData.summary.total_rent_due)}</div>
                </div>
                <div className="rounded-xl border border-slate-200 p-3">
                  <div className="text-[11px] text-slate-500">Rent Paid</div>
                  <div className="mt-1 font-bold text-emerald-700">{formatINR(ledgerData.summary.total_rent_paid)}</div>
                </div>
                <div className="rounded-xl border border-slate-200 p-3">
                  <div className="text-[11px] text-slate-500">Outstanding Dues</div>
                  <div className="mt-1 font-bold text-rose-600">{formatINR(ledgerData.summary.outstanding_balance)}</div>
                </div>
                <div className="rounded-xl border border-slate-200 p-3">
                  <div className="text-[11px] text-slate-500">Deposit Held</div>
                  <div className="mt-1 font-bold text-purple-700">{formatINR(ledgerData.summary.security_deposit_held)}</div>
                </div>
              </div>

              <div>
                <h5 className="mb-2 text-xs font-semibold uppercase text-slate-500">Rent Obligations</h5>
                <div className="space-y-2">
                  {ledgerData.obligations.map((ob) => (
                    <div key={ob.id} className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs">
                      <div>
                        <span className="font-semibold text-slate-800">{ob.category}</span> • Due {formatDate(ob.due_date)}
                      </div>
                      <div className="flex items-center gap-3">
                        <span>
                          {formatINR(ob.amount_allocated)} / {formatINR(ob.amount_due)}
                        </span>
                        <StatusBadge value={ob.status} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <h5 className="mb-2 text-xs font-semibold uppercase text-slate-500">Payment History (Immutable)</h5>
                <div className="space-y-2">
                  {ledgerData.payments.map((pm) => (
                    <div key={pm.id} className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs">
                      <div>
                        <span className="font-mono font-semibold text-slate-800">{pm.receipt_number}</span> •{' '}
                        {pm.payment_method} • {pm.payment_category} • {formatDate(pm.payment_date)}
                      </div>
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-slate-900">{formatINR(pm.amount)}</span>
                        <StatusBadge value={pm.verification_status} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </Modal>
      </div>
    </AppShell>
  );
}
