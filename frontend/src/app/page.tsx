'use client';

import React from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import {
  AlertCircle,
  ArrowRight,
  BedDouble,
  Building2,
  IndianRupee,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { StatusBadge } from '@/components/StatusBadge';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatINR } from '@/lib/format';
import type { DashboardOverviewDTO } from '@/types/pgteria';

export default function DashboardPage() {
  const { session } = useAuth();

  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard-overview', session?.organization.id],
    queryFn: () => apiRequest<DashboardOverviewDTO>('/dashboard/overview'),
    enabled: Boolean(session),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Executive Overview</h1>
            <p className="text-sm text-slate-500">
              Live occupancy, INR rental revenue, and security deposit liabilities across {session?.organization.name}.
            </p>
          </div>
          <div className="flex gap-2">
            <Link
              href="/properties"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Manage Beds
            </Link>
            <Link
              href="/tenants"
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Admit Tenant
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        {isLoading && <div className="rounded-2xl bg-white p-8 text-sm text-slate-500 border border-slate-200">Loading live metrics...</div>}

        {error && (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            {error instanceof Error ? error.message : 'Failed to load dashboard overview'}
          </div>
        )}

        {data && (
          <>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Occupancy Rate</span>
                  <BedDouble className="h-5 w-5 text-blue-600" />
                </div>
                <p className="mt-3 text-3xl font-bold text-slate-900">{data.occupancy_percentage}%</p>
                <p className="mt-1 text-xs text-slate-500">
                  {data.occupied_beds} occupied / {data.total_active_beds} active beds ({data.available_beds} available)
                </p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Rent Collected</span>
                  <IndianRupee className="h-5 w-5 text-emerald-600" />
                </div>
                <p className="mt-3 text-3xl font-bold text-slate-900">{formatINR(data.rent_collected)}</p>
                <p className="mt-1 text-xs text-slate-500">Pending dues: {formatINR(data.pending_dues)}</p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Deposits Held</span>
                  <ShieldCheck className="h-5 w-5 text-purple-600" />
                </div>
                <p className="mt-3 text-3xl font-bold text-slate-900">{formatINR(data.security_deposits_held)}</p>
                <p className="mt-1 text-xs text-slate-500">Refundable liability (excluded from revenue)</p>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">Active Residents</span>
                  <Users className="h-5 w-5 text-indigo-600" />
                </div>
                <p className="mt-3 text-3xl font-bold text-slate-900">{data.active_tenancies}</p>
                <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                  <AlertCircle className="h-3.5 w-3.5 text-amber-500" />
                  {data.open_complaints} open maintenance tickets
                </p>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="mb-4 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Building2 className="h-5 w-5 text-blue-600" />
                  <h2 className="text-lg font-semibold text-slate-900">Property Occupancy Breakdown</h2>
                </div>
                <span className="text-xs text-slate-500">{data.properties_count} properties</span>
              </div>

              {data.properties.length === 0 ? (
                <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center">
                  <p className="text-sm text-slate-600">No properties created yet.</p>
                  <Link href="/properties" className="mt-3 inline-block text-sm font-semibold text-blue-600 hover:underline">
                    Create your first PG property
                  </Link>
                </div>
              ) : (
                <div className="space-y-4">
                  {data.properties.map((prop) => (
                    <div key={prop.id} className="rounded-xl border border-slate-200 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-semibold text-slate-900">{prop.name}</span>
                            <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-mono text-slate-600">
                              {prop.code}
                            </span>
                            <StatusBadge value={prop.status} />
                          </div>
                          <p className="text-xs text-slate-500">
                            {prop.locality}, {prop.city} • {prop.gender_policy.replace(/_/g, ' ')}
                          </p>
                        </div>
                        <div className="text-right">
                          <p className="text-sm font-bold text-slate-900">{prop.occupancy_percentage}% occupied</p>
                          <p className="text-xs text-slate-500">
                            {prop.occupied_beds}/{prop.total_active_beds} beds • {prop.available_beds} available
                          </p>
                        </div>
                      </div>
                      <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-blue-600 transition-all"
                          style={{ width: `${Math.min(100, prop.occupancy_percentage)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
