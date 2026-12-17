'use client';

import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Shield, UserPlus } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { Modal } from '@/components/Modal';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatDate } from '@/lib/format';
import type { AuditLogDTO, OrgMemberDTO, PropertyDTO } from '@/types/pgteria';

export default function SettingsPage() {
  const { session, hasPermission } = useAuth();
  const qc = useQueryClient();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showAddStaff, setShowAddStaff] = useState(false);
  const [staffForm, setStaffForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    role_code: 'PROPERTY_MANAGER',
    scoped_property_ids: [] as string[],
  });

  const { data: membersRes } = useQuery({
    queryKey: ['org-members'],
    queryFn: () => apiRequest<{ items: OrgMemberDTO[] }>('/organizations/members'),
    enabled: Boolean(session),
  });

  const { data: propsRes } = useQuery({
    queryKey: ['properties'],
    queryFn: () => apiRequest<{ items: PropertyDTO[] }>('/properties'),
    enabled: Boolean(session),
  });

  const { data: auditRes } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: () => apiRequest<{ items: AuditLogDTO[] }>('/audit-logs?limit=50'),
    enabled: Boolean(session),
  });

  const addStaffMut = useMutation({
    mutationFn: () =>
      apiRequest('/organizations/members', {
        method: 'POST',
        body: JSON.stringify(staffForm),
      }),
    onSuccess: () => {
      setShowAddStaff(false);
      setStaffForm({
        full_name: '',
        email: '',
        phone: '',
        password: '',
        role_code: 'PROPERTY_MANAGER',
        scoped_property_ids: [],
      });
      setErrorMsg(null);
      qc.invalidateQueries({ queryKey: ['org-members'] });
      qc.invalidateQueries({ queryKey: ['audit-logs'] });
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Team RBAC & Audit Logs</h1>
            <p className="text-sm text-slate-500">
              Manage staff roles, property scopes, and inspect the immutable organization audit trail.
            </p>
          </div>
          {hasPermission('staff:manage') && (
            <button
              type="button"
              onClick={() => setShowAddStaff(true)}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <UserPlus className="h-4 w-4" />
              Add Team Member
            </button>
          )}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMsg}
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="mb-4 flex items-center gap-2">
            <Shield className="h-5 w-5 text-blue-600" />
            <h2 className="font-bold text-slate-900">Organization Members</h2>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {(membersRes?.items ?? []).map((m) => (
              <div key={m.id} className="rounded-xl border border-slate-200 p-4 text-sm">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">{m.full_name}</span>
                  <span className="rounded-md bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-700">
                    {m.role_code}
                  </span>
                </div>
                <p className="text-xs text-slate-500">
                  {m.email} • {m.phone}
                </p>
                {m.scoped_property_ids.length > 0 && (
                  <p className="mt-1 text-[11px] text-slate-400">
                    Scoped to {m.scoped_property_ids.length} property(s)
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="mb-4 font-bold text-slate-900">Immutable Audit Trail</h2>
          <div className="space-y-2">
            {(auditRes?.items ?? []).map((log) => (
              <div key={log.id} className="flex flex-col gap-1 rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <span className="font-mono font-semibold text-slate-800">{log.action}</span>{' '}
                  <span className="text-slate-500">
                    on {log.entity_type} ({log.entity_id.slice(0, 8)}…)
                  </span>
                  <div className="text-slate-500">by {log.actor_name}</div>
                </div>
                <div className="text-slate-400">{formatDate(log.created_at)}</div>
              </div>
            ))}
          </div>
        </div>

        <Modal open={showAddStaff} title="Add Staff / Manager / Accountant" onClose={() => setShowAddStaff(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addStaffMut.mutate();
            }}
            className="space-y-3"
          >
            <input
              required
              placeholder="Full Name"
              value={staffForm.full_name}
              onChange={(e) => setStaffForm({ ...staffForm, full_name: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="grid grid-cols-2 gap-3">
              <input
                type="email"
                required
                placeholder="Email"
                value={staffForm.email}
                onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Phone"
                value={staffForm.phone}
                onChange={(e) => setStaffForm({ ...staffForm, phone: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="password"
                required
                minLength={8}
                placeholder="Initial Password"
                value={staffForm.password}
                onChange={(e) => setStaffForm({ ...staffForm, password: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={staffForm.role_code}
                onChange={(e) => setStaffForm({ ...staffForm, role_code: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="PROPERTY_MANAGER">PROPERTY_MANAGER</option>
                <option value="STAFF">STAFF</option>
                <option value="ACCOUNTANT">ACCOUNTANT</option>
              </select>
            </div>

            {staffForm.role_code !== 'ACCOUNTANT' && (propsRes?.items ?? []).length > 0 && (
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Property Scope (leave unchecked for all properties)
                </label>
                <div className="space-y-1">
                  {(propsRes?.items ?? []).map((p) => (
                    <label key={p.id} className="flex items-center gap-2 text-xs text-slate-700">
                      <input
                        type="checkbox"
                        checked={staffForm.scoped_property_ids.includes(p.id)}
                        onChange={(e) => {
                          const next = e.target.checked
                            ? [...staffForm.scoped_property_ids, p.id]
                            : staffForm.scoped_property_ids.filter((id) => id !== p.id);
                          setStaffForm({ ...staffForm, scoped_property_ids: next });
                        }}
                      />
                      {p.name}
                    </label>
                  ))}
                </div>
              </div>
            )}

            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Add Team Member
            </button>
          </form>
        </Modal>
      </div>
    </AppShell>
  );
}
