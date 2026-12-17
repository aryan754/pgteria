'use client';

import React, { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Megaphone, UtensilsCrossed, Wrench } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { Modal } from '@/components/Modal';
import { StatusBadge } from '@/components/StatusBadge';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatDate, todayISO } from '@/lib/format';
import type { AnnouncementDTO, ComplaintDTO, FoodMenuDTO, PropertyDTO, TenancyDTO } from '@/types/pgteria';

export default function OperationsPage() {
  const { session, hasPermission } = useAuth();
  const qc = useQueryClient();
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showMenuModal, setShowMenuModal] = useState(false);
  const [menuForm, setMenuForm] = useState({
    property_id: '',
    menu_date: todayISO(),
    meal_type: 'BREAKFAST',
    items_description: '',
  });

  const [showAnnModal, setShowAnnModal] = useState(false);
  const [annForm, setAnnForm] = useState({ property_id: '', title: '', description: '' });

  const [showCmpModal, setShowCmpModal] = useState(false);
  const [cmpForm, setCmpForm] = useState({
    tenancy_id: '',
    category: 'PLUMBING',
    priority: 'MEDIUM',
    description: '',
  });

  const { data: propsRes } = useQuery({
    queryKey: ['properties'],
    queryFn: () => apiRequest<{ items: PropertyDTO[] }>('/properties'),
    enabled: Boolean(session),
  });

  const { data: tenanciesRes } = useQuery({
    queryKey: ['tenancies'],
    queryFn: () => apiRequest<{ items: TenancyDTO[] }>('/tenancies?status=ACTIVE'),
    enabled: Boolean(session),
  });

  const { data: menusRes } = useQuery({
    queryKey: ['food-menus'],
    queryFn: () => apiRequest<{ items: FoodMenuDTO[] }>('/food/menus'),
    enabled: Boolean(session),
  });

  const { data: annsRes } = useQuery({
    queryKey: ['announcements'],
    queryFn: () => apiRequest<{ items: AnnouncementDTO[] }>('/announcements'),
    enabled: Boolean(session),
  });

  const { data: cmpsRes } = useQuery({
    queryKey: ['complaints'],
    queryFn: () => apiRequest<{ items: ComplaintDTO[] }>('/complaints'),
    enabled: Boolean(session),
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['food-menus'] });
    qc.invalidateQueries({ queryKey: ['announcements'] });
    qc.invalidateQueries({ queryKey: ['complaints'] });
    qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
  };

  const publishMenuMut = useMutation({
    mutationFn: () => apiRequest('/food/menus', { method: 'POST', body: JSON.stringify(menuForm) }),
    onSuccess: () => {
      setShowMenuModal(false);
      setMenuForm({ ...menuForm, items_description: '' });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createAnnMut = useMutation({
    mutationFn: () => apiRequest('/announcements', { method: 'POST', body: JSON.stringify(annForm) }),
    onSuccess: () => {
      setShowAnnModal(false);
      setAnnForm({ property_id: '', title: '', description: '' });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createCmpMut = useMutation({
    mutationFn: () => {
      const tenancy = (tenanciesRes?.items ?? []).find((t) => t.id === cmpForm.tenancy_id);
      if (!tenancy) throw new Error('Select an active tenancy');
      return apiRequest('/complaints', {
        method: 'POST',
        body: JSON.stringify({
          property_id: tenancy.property_id,
          room_id: tenancy.room_id,
          tenant_id: tenancy.tenant_id,
          category: cmpForm.category,
          priority: cmpForm.priority,
          description: cmpForm.description,
        }),
      });
    },
    onSuccess: () => {
      setShowCmpModal(false);
      setCmpForm({ tenancy_id: '', category: 'PLUMBING', priority: 'MEDIUM', description: '' });
      setErrorMsg(null);
      refresh();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const updateCmpMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiRequest(`/complaints/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status, resolution_notes: `Updated to ${status}` }),
      }),
    onSuccess: () => refresh(),
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Daily Operations</h1>
          <p className="text-sm text-slate-500">
            Meal schedules, property broadcasts, and maintenance complaint tracking.
          </p>
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <UtensilsCrossed className="h-5 w-5 text-blue-600" />
                <h2 className="font-bold text-slate-900">Food Menus</h2>
              </div>
              {hasPermission('food:manage') && (
                <button
                  type="button"
                  onClick={() => setShowMenuModal(true)}
                  className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Publish Menu
                </button>
              )}
            </div>
            <div className="space-y-2.5">
              {(menusRes?.items ?? []).map((m) => (
                <div key={m.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                  <div className="flex items-center justify-between text-xs text-slate-500">
                    <span className="font-semibold text-slate-800">{m.property_name}</span>
                    <span>
                      {formatDate(m.menu_date)} • {m.meal_type}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-700">{m.items_description}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5">
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Megaphone className="h-5 w-5 text-indigo-600" />
                <h2 className="font-bold text-slate-900">Announcements</h2>
              </div>
              {hasPermission('announcement:manage') && (
                <button
                  type="button"
                  onClick={() => setShowAnnModal(true)}
                  className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  Post Notice
                </button>
              )}
            </div>
            <div className="space-y-2.5">
              {(annsRes?.items ?? []).map((a) => (
                <div key={a.id} className="rounded-xl border border-slate-200 p-3 text-sm">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{a.title}</span>
                    <span className="text-xs text-slate-400">{formatDate(a.published_at)}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600">{a.description}</p>
                  <p className="mt-1 text-[11px] text-slate-400">{a.property_name}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Wrench className="h-5 w-5 text-amber-600" />
              <h2 className="font-bold text-slate-900">Maintenance Complaints</h2>
            </div>
            {hasPermission('complaint:create') && (
              <button
                type="button"
                onClick={() => setShowCmpModal(true)}
                className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
              >
                Log Ticket
              </button>
            )}
          </div>
          <div className="space-y-3">
            {(cmpsRes?.items ?? []).map((c) => (
              <div key={c.id} className="flex flex-col gap-3 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-700">{c.ticket_code}</span>
                    <StatusBadge value={c.priority} />
                    <StatusBadge value={c.status} />
                  </div>
                  <p className="mt-1 text-sm font-medium text-slate-900">{c.description}</p>
                  <p className="text-xs text-slate-500">
                    {c.property_name} • Room {c.room_number} • {c.tenant_name} ({c.category})
                  </p>
                </div>
                {hasPermission('complaint:update') && c.status !== 'CLOSED' && (
                  <div className="flex gap-2">
                    {c.status === 'OPEN' && (
                      <button
                        type="button"
                        onClick={() => updateCmpMut.mutate({ id: c.id, status: 'IN_PROGRESS' })}
                        className="rounded-lg bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700"
                      >
                        Start Work
                      </button>
                    )}
                    {c.status !== 'RESOLVED' && (
                      <button
                        type="button"
                        onClick={() => updateCmpMut.mutate({ id: c.id, status: 'RESOLVED' })}
                        className="rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700"
                      >
                        Resolve
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>

        <Modal open={showMenuModal} title="Publish Daily Meal Menu" onClose={() => setShowMenuModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              publishMenuMut.mutate();
            }}
            className="space-y-3"
          >
            <select
              required
              value={menuForm.property_id}
              onChange={(e) => setMenuForm({ ...menuForm, property_id: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Select Property</option>
              {(propsRes?.items ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-3">
              <input
                type="date"
                required
                value={menuForm.menu_date}
                onChange={(e) => setMenuForm({ ...menuForm, menu_date: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={menuForm.meal_type}
                onChange={(e) => setMenuForm({ ...menuForm, meal_type: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="BREAKFAST">BREAKFAST</option>
                <option value="LUNCH">LUNCH</option>
                <option value="SNACKS">SNACKS</option>
                <option value="DINNER">DINNER</option>
              </select>
            </div>
            <textarea
              required
              rows={3}
              placeholder="Menu items..."
              value={menuForm.items_description}
              onChange={(e) => setMenuForm({ ...menuForm, items_description: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Publish Menu
            </button>
          </form>
        </Modal>

        <Modal open={showAnnModal} title="Post Property Announcement" onClose={() => setShowAnnModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createAnnMut.mutate();
            }}
            className="space-y-3"
          >
            <select
              required
              value={annForm.property_id}
              onChange={(e) => setAnnForm({ ...annForm, property_id: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Select Property</option>
              {(propsRes?.items ?? []).map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
            <input
              required
              placeholder="Title"
              value={annForm.title}
              onChange={(e) => setAnnForm({ ...annForm, title: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <textarea
              required
              rows={3}
              placeholder="Announcement details..."
              value={annForm.description}
              onChange={(e) => setAnnForm({ ...annForm, description: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white">
              Publish Announcement
            </button>
          </form>
        </Modal>

        <Modal open={showCmpModal} title="Log Maintenance Complaint" onClose={() => setShowCmpModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createCmpMut.mutate();
            }}
            className="space-y-3"
          >
            <select
              required
              value={cmpForm.tenancy_id}
              onChange={(e) => setCmpForm({ ...cmpForm, tenancy_id: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Select Resident / Room</option>
              {(tenanciesRes?.items ?? []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.tenant_name} — {t.property_name} Room {t.room_number}
                </option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-3">
              <select
                value={cmpForm.category}
                onChange={(e) => setCmpForm({ ...cmpForm, category: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="PLUMBING">PLUMBING</option>
                <option value="ELECTRICAL">ELECTRICAL</option>
                <option value="CLEANING">CLEANING</option>
                <option value="FOOD">FOOD</option>
                <option value="WIFI">WIFI</option>
                <option value="FURNITURE">FURNITURE</option>
                <option value="SECURITY">SECURITY</option>
                <option value="OTHER">OTHER</option>
              </select>
              <select
                value={cmpForm.priority}
                onChange={(e) => setCmpForm({ ...cmpForm, priority: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="LOW">LOW</option>
                <option value="MEDIUM">MEDIUM</option>
                <option value="HIGH">HIGH</option>
                <option value="URGENT">URGENT</option>
              </select>
            </div>
            <textarea
              required
              rows={3}
              placeholder="Describe the issue..."
              value={cmpForm.description}
              onChange={(e) => setCmpForm({ ...cmpForm, description: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-slate-900 py-2.5 text-sm font-semibold text-white">
              Submit Complaint
            </button>
          </form>
        </Modal>
      </div>
    </AppShell>
  );
}
