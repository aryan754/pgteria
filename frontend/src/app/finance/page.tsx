'use client';

import React, { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Plus, RotateCcw } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { Modal } from '@/components/Modal';
import { StatusBadge } from '@/components/StatusBadge';
import { apiRequest, newIdempotencyKey } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatDate, formatINR, todayISO } from '@/lib/format';
import type { PaymentDTO, RentObligationDTO, TenancyDTO } from '@/types/pgteria';

export default function FinancePage() {
  const { session, hasPermission } = useAuth();
  const qc = useQueryClient();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showObligationModal, setShowObligationModal] = useState(false);
  const [obForm, setObForm] = useState({
    tenancy_id: '',
    billing_period_start: todayISO(),
    billing_period_end: todayISO(),
    due_date: todayISO(),
    amount_due: '8500.00',
    category: 'RENT',
  });

  const [showPaymentModal, setShowPaymentModal] = useState(false);
  const [pmtForm, setPmtForm] = useState({
    tenancy_id: '',
    amount: '',
    payment_date: todayISO(),
    payment_method: 'UPI',
    payment_category: 'RENT',
    obligation_id: '',
    reference_number: '',
    notes: '',
  });

  const [reverseTarget, setReverseTarget] = useState<PaymentDTO | null>(null);
  const [reverseReason, setReverseReason] = useState('');

  const { data: tenanciesRes } = useQuery({
    queryKey: ['tenancies'],
    queryFn: () => apiRequest<{ items: TenancyDTO[] }>('/tenancies?status=ACTIVE'),
    enabled: Boolean(session),
  });

  const { data: obsRes } = useQuery({
    queryKey: ['obligations'],
    queryFn: () => apiRequest<{ items: RentObligationDTO[] }>('/obligations'),
    enabled: Boolean(session),
  });

  const { data: pmtsRes } = useQuery({
    queryKey: ['payments'],
    queryFn: () => apiRequest<{ items: PaymentDTO[] }>('/payments'),
    enabled: Boolean(session),
  });

  const activeTenancies = tenanciesRes?.items ?? [];
  const obligations = obsRes?.items ?? [];
  const payments = pmtsRes?.items ?? [];

  const tenancyOpenObligations = useMemo(
    () => obligations.filter((o) => o.tenancy_id === pmtForm.tenancy_id && o.status !== 'PAID'),
    [obligations, pmtForm.tenancy_id]
  );

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['obligations'] });
    qc.invalidateQueries({ queryKey: ['payments'] });
    qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
    qc.invalidateQueries({ queryKey: ['tenant-ledger'] });
  };

  const createObMut = useMutation({
    mutationFn: () =>
      apiRequest('/obligations', {
        method: 'POST',
        body: JSON.stringify(obForm),
      }),
    onSuccess: () => {
      setShowObligationModal(false);
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const recordPmtMut = useMutation({
    mutationFn: () => {
      const allocations =
        pmtForm.payment_category === 'RENT' && pmtForm.obligation_id
          ? [{ obligation_id: pmtForm.obligation_id, amount: pmtForm.amount }]
          : undefined;
      return apiRequest('/payments', {
        method: 'POST',
        idempotencyKey: newIdempotencyKey(),
        body: JSON.stringify({
          tenancy_id: pmtForm.tenancy_id,
          amount: pmtForm.amount,
          payment_date: pmtForm.payment_date,
          payment_method: pmtForm.payment_method,
          payment_category: pmtForm.payment_category,
          allocations,
          reference_number: pmtForm.reference_number || undefined,
          notes: pmtForm.notes || undefined,
        }),
      });
    },
    onSuccess: () => {
      setShowPaymentModal(false);
      setPmtForm({
        tenancy_id: '',
        amount: '',
        payment_date: todayISO(),
        payment_method: 'UPI',
        payment_category: 'RENT',
        obligation_id: '',
        reference_number: '',
        notes: '',
      });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const verifyMut = useMutation({
    mutationFn: (paymentId: string) => apiRequest(`/payments/${paymentId}/verify`, { method: 'POST' }),
    onSuccess: () => {
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const reverseMut = useMutation({
    mutationFn: () =>
      apiRequest(`/payments/${reverseTarget?.id}/reverse`, {
        method: 'POST',
        body: JSON.stringify({ reason: reverseReason }),
      }),
    onSuccess: () => {
      setReverseTarget(null);
      setReverseReason('');
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Rent Obligations & INR Ledger</h1>
            <p className="text-sm text-slate-500">
              Append-only INR payments, partial allocations, security deposit separation, and audited reversals.
            </p>
          </div>
          {hasPermission('payment:record') && (
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setShowObligationModal(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-4 w-4" />
                Add Obligation
              </button>
              <button
                type="button"
                onClick={() => setShowPaymentModal(true)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
              >
                <Plus className="h-4 w-4" />
                Record Payment
              </button>
            </div>
          )}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-4 text-base font-bold text-slate-900">Rent & Utility Obligations</h2>
            <div className="space-y-3">
              {obligations.length === 0 && <p className="text-sm text-slate-500">No obligations recorded yet.</p>}
              {obligations.map((ob) => (
                <div key={ob.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3.5 text-sm">
                  <div>
                    <div className="font-semibold text-slate-900">
                      {ob.tenant_name} <span className="text-xs font-normal text-slate-500">({ob.category})</span>
                    </div>
                    <div className="text-xs text-slate-500">
                      {ob.property_name} • Due {formatDate(ob.due_date)}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-bold text-slate-900">{formatINR(ob.amount_due)}</div>
                    <div className="mt-1 flex items-center justify-end gap-2">
                      <span className="text-xs text-slate-500">Paid: {formatINR(ob.amount_allocated)}</span>
                      <StatusBadge value={ob.status} />
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-4 text-base font-bold text-slate-900">Immutable Payment Receipts</h2>
            <div className="space-y-3">
              {payments.length === 0 && <p className="text-sm text-slate-500">No payments recorded yet.</p>}
              {payments.map((pm) => (
                <div key={pm.id} className="rounded-xl border border-slate-200 p-3.5 text-sm">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-slate-700">{pm.receipt_number}</span>
                        <StatusBadge value={pm.verification_status} />
                      </div>
                      <div className="mt-1 font-semibold text-slate-900">{pm.tenant_name}</div>
                      <div className="text-xs text-slate-500">
                        {pm.payment_method} • {pm.payment_category.replace(/_/g, ' ')} • {formatDate(pm.payment_date)}
                        {pm.reference_number ? ` • Ref: ${pm.reference_number}` : ''}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-base font-bold text-slate-900">{formatINR(pm.amount)}</div>
                      <div className="mt-2 flex justify-end gap-1.5">
                        {pm.verification_status === 'RECORDED' && hasPermission('payment:verify') && (
                          <button
                            type="button"
                            onClick={() => verifyMut.mutate(pm.id)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 hover:bg-emerald-100"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Verify
                          </button>
                        )}
                        {pm.verification_status !== 'REVERSED' && hasPermission('adjustment:create') && (
                          <button
                            type="button"
                            onClick={() => setReverseTarget(pm)}
                            className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            <RotateCcw className="h-3.5 w-3.5" />
                            Reverse
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <Modal open={showObligationModal} title="Create Rent / Utility Obligation" onClose={() => setShowObligationModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createObMut.mutate();
            }}
            className="space-y-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">Active Tenancy</label>
              <select
                required
                value={obForm.tenancy_id}
                onChange={(e) => {
                  const chosen = activeTenancies.find((t) => t.id === e.target.value);
                  setObForm({
                    ...obForm,
                    tenancy_id: e.target.value,
                    amount_due: chosen ? chosen.agreed_monthly_rent : obForm.amount_due,
                  });
                }}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select Tenant Stay</option>
                {activeTenancies.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.tenant_name} — {t.property_name} (Room {t.room_number}, {t.bed_label})
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Category</label>
                <select
                  value={obForm.category}
                  onChange={(e) => setObForm({ ...obForm, category: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="RENT">RENT</option>
                  <option value="ELECTRICITY">ELECTRICITY</option>
                  <option value="MAINTENANCE">MAINTENANCE</option>
                  <option value="LATE_FEE">LATE_FEE</option>
                  <option value="OTHER">OTHER</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Amount Due (INR)</label>
                <input
                  required
                  value={obForm.amount_due}
                  onChange={(e) => setObForm({ ...obForm, amount_due: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Period Start</label>
                <input
                  type="date"
                  required
                  value={obForm.billing_period_start}
                  onChange={(e) => setObForm({ ...obForm, billing_period_start: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Period End</label>
                <input
                  type="date"
                  required
                  value={obForm.billing_period_end}
                  onChange={(e) => setObForm({ ...obForm, billing_period_end: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Due Date</label>
                <input
                  type="date"
                  required
                  value={obForm.due_date}
                  onChange={(e) => setObForm({ ...obForm, due_date: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Create Obligation
            </button>
          </form>
        </Modal>

        <Modal open={showPaymentModal} title="Record Payment (Idempotent)" onClose={() => setShowPaymentModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              recordPmtMut.mutate();
            }}
            className="space-y-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-700">Tenancy</label>
              <select
                required
                value={pmtForm.tenancy_id}
                onChange={(e) => setPmtForm({ ...pmtForm, tenancy_id: e.target.value, obligation_id: '' })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select Tenant Stay</option>
                {activeTenancies.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.tenant_name} — {t.property_name} ({t.bed_label})
                  </option>
                ))}
              </select>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Category</label>
                <select
                  value={pmtForm.payment_category}
                  onChange={(e) => setPmtForm({ ...pmtForm, payment_category: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="RENT">RENT</option>
                  <option value="SECURITY_DEPOSIT">SECURITY_DEPOSIT</option>
                  <option value="MISCELLANEOUS">MISCELLANEOUS</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Method</label>
                <select
                  value={pmtForm.payment_method}
                  onChange={(e) => setPmtForm({ ...pmtForm, payment_method: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="UPI">UPI</option>
                  <option value="CASH">CASH</option>
                  <option value="BANK_TRANSFER">BANK_TRANSFER</option>
                  <option value="OTHER">OTHER</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Amount (INR)</label>
                <input
                  required
                  placeholder="5000.00"
                  value={pmtForm.amount}
                  onChange={(e) => setPmtForm({ ...pmtForm, amount: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            {pmtForm.payment_category === 'RENT' && tenancyOpenObligations.length > 0 && (
              <div>
                <label className="block text-xs font-medium text-slate-700">Allocate to Obligation</label>
                <select
                  value={pmtForm.obligation_id}
                  onChange={(e) => {
                    const ob = tenancyOpenObligations.find((o) => o.id === e.target.value);
                    setPmtForm({
                      ...pmtForm,
                      obligation_id: e.target.value,
                      amount: pmtForm.amount || ob?.balance_remaining || '',
                    });
                  }}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Unallocated / Advance Balance</option>
                  {tenancyOpenObligations.map((ob) => (
                    <option key={ob.id} value={ob.id}>
                      {ob.category} (Due {ob.due_date}) — Remaining {formatINR(ob.balance_remaining)}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Payment Date</label>
                <input
                  type="date"
                  required
                  value={pmtForm.payment_date}
                  onChange={(e) => setPmtForm({ ...pmtForm, payment_date: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Reference / UTR (optional)</label>
                <input
                  value={pmtForm.reference_number}
                  onChange={(e) => setPmtForm({ ...pmtForm, reference_number: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={recordPmtMut.isPending}
              className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Record Payment Receipt
            </button>
          </form>
        </Modal>

        <Modal
          open={Boolean(reverseTarget)}
          title={`Reverse Receipt ${reverseTarget?.receipt_number ?? ''}`}
          onClose={() => setReverseTarget(null)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              reverseMut.mutate();
            }}
            className="space-y-4"
          >
            <p className="text-xs text-slate-600">
              Historical payments are immutable. Reversing creates an audited reversal entry and restores the obligation balance.
            </p>
            <textarea
              required
              minLength={3}
              rows={3}
              placeholder="Mandatory reversal reason (e.g. Incorrect UPI reference / bounced transfer)"
              value={reverseReason}
              onChange={(e) => setReverseReason(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-rose-600 py-2.5 text-sm font-semibold text-white">
              Confirm Audited Reversal
            </button>
          </form>
        </Modal>
      </div>
    </AppShell>
  );
}
