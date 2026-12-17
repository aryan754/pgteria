'use client';

import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BedDouble, Building2, Layers, Plus, Wrench } from 'lucide-react';
import { AppShell } from '@/components/AppShell';
import { Modal } from '@/components/Modal';
import { StatusBadge } from '@/components/StatusBadge';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { formatINR } from '@/lib/format';
import type { BedStatus, PropertyDTO } from '@/types/pgteria';

export default function PropertiesPage() {
  const { session, hasPermission } = useAuth();
  const qc = useQueryClient();
  const [selectedPropertyId, setSelectedPropertyId] = useState<string>('');
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [showPropModal, setShowPropModal] = useState(false);
  const [propForm, setPropForm] = useState({
    code: '',
    name: '',
    address_line: '',
    locality: '',
    city: 'Pune',
    gender_policy: 'MALE_ONLY',
  });

  const [buildingModalPropId, setBuildingModalPropId] = useState<string | null>(null);
  const [buildingForm, setBuildingForm] = useState({ code: '', name: '' });

  const [floorModalBuildingId, setFloorModalBuildingId] = useState<string | null>(null);
  const [floorForm, setFloorForm] = useState({ floor_number: 1, floor_name: 'First Floor' });

  const [roomModalFloorId, setRoomModalFloorId] = useState<string | null>(null);
  const [roomForm, setRoomForm] = useState({
    room_number: '',
    room_type: 'DOUBLE',
    target_capacity: 2,
    monthly_rent: '9500.00',
    security_deposit: '18000.00',
    gender_policy: 'MALE_ONLY',
    facilities: 'WiFi, Attached Bath',
  });

  const [bedModalRoomId, setBedModalRoomId] = useState<string | null>(null);
  const [bedForm, setBedForm] = useState({ bed_label: '', status: 'AVAILABLE' });

  const { data: propsRes } = useQuery({
    queryKey: ['properties'],
    queryFn: () => apiRequest<{ items: PropertyDTO[] }>('/properties'),
    enabled: Boolean(session),
  });

  const properties = propsRes?.items ?? [];

  useEffect(() => {
    if (!selectedPropertyId && properties.length > 0) {
      setSelectedPropertyId(properties[0].id);
    }
  }, [properties, selectedPropertyId]);

  const { data: hierarchy, isLoading: loadingHierarchy } = useQuery({
    queryKey: ['property-hierarchy', selectedPropertyId],
    queryFn: () => apiRequest<PropertyDTO>(`/properties/${selectedPropertyId}?include_hierarchy=true`),
    enabled: Boolean(selectedPropertyId),
  });

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: ['properties'] });
    qc.invalidateQueries({ queryKey: ['property-hierarchy'] });
    qc.invalidateQueries({ queryKey: ['dashboard-overview'] });
  };

  const createPropertyMut = useMutation({
    mutationFn: () =>
      apiRequest<PropertyDTO>('/properties', {
        method: 'POST',
        body: JSON.stringify(propForm),
      }),
    onSuccess: (created) => {
      setShowPropModal(false);
      setPropForm({ code: '', name: '', address_line: '', locality: '', city: 'Pune', gender_policy: 'MALE_ONLY' });
      setSelectedPropertyId(created.id);
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createBuildingMut = useMutation({
    mutationFn: () =>
      apiRequest(`/properties/${buildingModalPropId}/buildings`, {
        method: 'POST',
        body: JSON.stringify(buildingForm),
      }),
    onSuccess: () => {
      setBuildingModalPropId(null);
      setBuildingForm({ code: '', name: '' });
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createFloorMut = useMutation({
    mutationFn: () =>
      apiRequest(`/buildings/${floorModalBuildingId}/floors`, {
        method: 'POST',
        body: JSON.stringify(floorForm),
      }),
    onSuccess: () => {
      setFloorModalBuildingId(null);
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createRoomMut = useMutation({
    mutationFn: () =>
      apiRequest(`/floors/${roomModalFloorId}/rooms`, {
        method: 'POST',
        body: JSON.stringify({
          ...roomForm,
          target_capacity: Number(roomForm.target_capacity),
          facilities: roomForm.facilities
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
        }),
      }),
    onSuccess: () => {
      setRoomModalFloorId(null);
      setRoomForm({ ...roomForm, room_number: '' });
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const createBedMut = useMutation({
    mutationFn: () =>
      apiRequest(`/rooms/${bedModalRoomId}/beds`, {
        method: 'POST',
        body: JSON.stringify(bedForm),
      }),
    onSuccess: () => {
      setBedModalRoomId(null);
      setBedForm({ bed_label: '', status: 'AVAILABLE' });
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  const updateBedStatusMut = useMutation({
    mutationFn: ({ bedId, status }: { bedId: string; status: BedStatus }) =>
      apiRequest(`/beds/${bedId}`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      refreshAll();
    },
    onError: (err: Error) => setErrorMsg(err.message),
  });

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Properties & Bed Inventory</h1>
            <p className="text-sm text-slate-500">
              5-tier hierarchy: Property → Building → Floor → Room → Bed with dynamic occupancy.
            </p>
          </div>
          {hasPermission('property:create') && (
            <button
              type="button"
              onClick={() => setShowPropModal(true)}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <Plus className="h-4 w-4" />
              New Property
            </button>
          )}
        </div>

        {errorMsg && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {errorMsg}
          </div>
        )}

        {properties.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {properties.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setSelectedPropertyId(p.id)}
                className={`rounded-xl border px-4 py-2.5 text-left text-sm transition ${
                  selectedPropertyId === p.id
                    ? 'border-blue-600 bg-blue-50 text-blue-900 shadow-sm'
                    : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                }`}
              >
                <div className="font-semibold">{p.name}</div>
                <div className="text-xs text-slate-500">
                  {p.occupied_beds}/{p.total_active_beds} beds • {p.occupancy_percentage}%
                </div>
              </button>
            ))}
          </div>
        )}

        {loadingHierarchy && <div className="rounded-2xl bg-white p-8 text-sm text-slate-500 border border-slate-200">Loading hierarchy...</div>}

        {hierarchy && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5">
              <div>
                <div className="flex items-center gap-2">
                  <Building2 className="h-5 w-5 text-blue-600" />
                  <h2 className="text-lg font-bold text-slate-900">{hierarchy.name}</h2>
                  <StatusBadge value={hierarchy.status} />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {hierarchy.address_line}, {hierarchy.locality}, {hierarchy.city} • {hierarchy.gender_policy.replace(/_/g, ' ')}
                </p>
              </div>
              {hasPermission('hierarchy:manage') && (
                <button
                  type="button"
                  onClick={() => setBuildingModalPropId(hierarchy.id)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Building
                </button>
              )}
            </div>

            {(hierarchy.buildings ?? []).map((bldg) => (
              <div key={bldg.id} className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div>
                    <h3 className="font-semibold text-slate-900">
                      {bldg.name} <span className="ml-1 text-xs font-mono text-slate-400">({bldg.code})</span>
                    </h3>
                  </div>
                  {hasPermission('hierarchy:manage') && (
                    <button
                      type="button"
                      onClick={() => setFloorModalBuildingId(bldg.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-200"
                    >
                      <Layers className="h-3.5 w-3.5" />
                      Add Floor
                    </button>
                  )}
                </div>

                {(bldg.floors ?? []).map((floor) => (
                  <div key={floor.id} className="rounded-xl bg-slate-50 p-4 space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-slate-800">
                        Floor {floor.floor_number}: {floor.floor_name}
                      </span>
                      {hasPermission('hierarchy:manage') && (
                        <button
                          type="button"
                          onClick={() => setRoomModalFloorId(floor.id)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          <Plus className="h-3 w-3" />
                          Add Room
                        </button>
                      )}
                    </div>

                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {floor.rooms.map((room) => (
                        <div key={room.id} className="rounded-xl border border-slate-200 bg-white p-4">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="font-bold text-slate-900">Room {room.room_number}</span>
                                <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                                  {room.room_type}
                                </span>
                              </div>
                              <p className="mt-0.5 text-xs text-slate-500">
                                Rent: {formatINR(room.monthly_rent)}/mo • Deposit: {formatINR(room.security_deposit)}
                              </p>
                            </div>
                            <div className="text-right">
                              <span className="text-xs font-semibold text-blue-700">
                                {room.occupancy?.occupied_beds ?? 0}/{room.occupancy?.total_active_beds ?? 0} occupied
                              </span>
                              {hasPermission('hierarchy:manage') && (
                                <button
                                  type="button"
                                  onClick={() => setBedModalRoomId(room.id)}
                                  className="mt-1 block text-[11px] font-semibold text-blue-600 hover:underline"
                                >
                                  + Add Bed
                                </button>
                              )}
                            </div>
                          </div>

                          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                            {room.beds.map((bed) => (
                              <div
                                key={bed.id}
                                className={`rounded-lg border p-2.5 text-xs ${
                                  bed.status === 'OCCUPIED'
                                    ? 'border-blue-200 bg-blue-50/70'
                                    : bed.status === 'AVAILABLE'
                                    ? 'border-emerald-200 bg-emerald-50/60'
                                    : bed.status === 'MAINTENANCE'
                                    ? 'border-orange-200 bg-orange-50/70'
                                    : 'border-slate-200 bg-slate-100'
                                }`}
                              >
                                <div className="flex items-center justify-between">
                                  <span className="flex items-center gap-1 font-semibold text-slate-900">
                                    <BedDouble className="h-3.5 w-3.5" />
                                    {bed.bed_label}
                                  </span>
                                  {bed.status !== 'OCCUPIED' && hasPermission('hierarchy:manage') && (
                                    <button
                                      type="button"
                                      title="Toggle Maintenance"
                                      onClick={() =>
                                        updateBedStatusMut.mutate({
                                          bedId: bed.id,
                                          status: bed.status === 'MAINTENANCE' ? 'AVAILABLE' : 'MAINTENANCE',
                                        })
                                      }
                                      className="rounded p-0.5 text-slate-500 hover:bg-white"
                                    >
                                      <Wrench className="h-3 w-3" />
                                    </button>
                                  )}
                                </div>
                                <div className="mt-1.5">
                                  <StatusBadge value={bed.status} />
                                </div>
                                {bed.occupant_name && (
                                  <p className="mt-1 truncate text-[11px] font-medium text-blue-900">
                                    {bed.occupant_name}
                                  </p>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ))}
          </div>
        )}

        <Modal open={showPropModal} title="Add PG Property" onClose={() => setShowPropModal(false)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createPropertyMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Code</label>
                <input
                  required
                  value={propForm.code}
                  onChange={(e) => setPropForm({ ...propForm, code: e.target.value })}
                  placeholder="SR-BAN"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">Gender Policy</label>
                <select
                  value={propForm.gender_policy}
                  onChange={(e) => setPropForm({ ...propForm, gender_policy: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="MALE_ONLY">MALE_ONLY</option>
                  <option value="FEMALE_ONLY">FEMALE_ONLY</option>
                  <option value="CO_ED">CO_ED</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Property Name</label>
              <input
                required
                value={propForm.name}
                onChange={(e) => setPropForm({ ...propForm, name: e.target.value })}
                placeholder="Sunrise PG Baner"
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700">Address</label>
              <input
                required
                value={propForm.address_line}
                onChange={(e) => setPropForm({ ...propForm, address_line: e.target.value })}
                className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700">Locality</label>
                <input
                  required
                  value={propForm.locality}
                  onChange={(e) => setPropForm({ ...propForm, locality: e.target.value })}
                  placeholder="Baner"
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700">City</label>
                <input
                  required
                  value={propForm.city}
                  onChange={(e) => setPropForm({ ...propForm, city: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={createPropertyMut.isPending}
              className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Create Property
            </button>
          </form>
        </Modal>

        <Modal open={Boolean(buildingModalPropId)} title="Add Building" onClose={() => setBuildingModalPropId(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createBuildingMut.mutate();
            }}
            className="space-y-4"
          >
            <input
              required
              placeholder="Code (e.g. BLD-B)"
              value={buildingForm.code}
              onChange={(e) => setBuildingForm({ ...buildingForm, code: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Building Name (e.g. Wing B)"
              value={buildingForm.name}
              onChange={(e) => setBuildingForm({ ...buildingForm, name: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Create Building
            </button>
          </form>
        </Modal>

        <Modal open={Boolean(floorModalBuildingId)} title="Add Floor" onClose={() => setFloorModalBuildingId(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createFloorMut.mutate();
            }}
            className="space-y-4"
          >
            <input
              type="number"
              required
              value={floorForm.floor_number}
              onChange={(e) => setFloorForm({ ...floorForm, floor_number: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Floor Name (e.g. Third Floor)"
              value={floorForm.floor_name}
              onChange={(e) => setFloorForm({ ...floorForm, floor_name: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Create Floor
            </button>
          </form>
        </Modal>

        <Modal open={Boolean(roomModalFloorId)} title="Add Room" onClose={() => setRoomModalFloorId(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createRoomMut.mutate();
            }}
            className="space-y-3"
          >
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Room No (e.g. 103)"
                value={roomForm.room_number}
                onChange={(e) => setRoomForm({ ...roomForm, room_number: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={roomForm.room_type}
                onChange={(e) => setRoomForm({ ...roomForm, room_type: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="SINGLE">SINGLE</option>
                <option value="DOUBLE">DOUBLE</option>
                <option value="TRIPLE">TRIPLE</option>
                <option value="FOUR_SHARING">FOUR_SHARING</option>
                <option value="CUSTOM">CUSTOM</option>
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Monthly Rent (INR)"
                value={roomForm.monthly_rent}
                onChange={(e) => setRoomForm({ ...roomForm, monthly_rent: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Security Deposit (INR)"
                value={roomForm.security_deposit}
                onChange={(e) => setRoomForm({ ...roomForm, security_deposit: e.target.value })}
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <input
              placeholder="Facilities (comma separated)"
              value={roomForm.facilities}
              onChange={(e) => setRoomForm({ ...roomForm, facilities: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Create Room
            </button>
          </form>
        </Modal>

        <Modal open={Boolean(bedModalRoomId)} title="Add Bed" onClose={() => setBedModalRoomId(null)}>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createBedMut.mutate();
            }}
            className="space-y-4"
          >
            <input
              required
              placeholder="Bed Label (e.g. Bed C)"
              value={bedForm.bed_label}
              onChange={(e) => setBedForm({ ...bedForm, bed_label: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              value={bedForm.status}
              onChange={(e) => setBedForm({ ...bedForm, status: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="AVAILABLE">AVAILABLE</option>
              <option value="MAINTENANCE">MAINTENANCE</option>
              <option value="INACTIVE">INACTIVE</option>
            </select>
            <button type="submit" className="w-full rounded-xl bg-blue-600 py-2.5 text-sm font-semibold text-white">
              Add Bed
            </button>
          </form>
        </Modal>
      </div>
    </AppShell>
  );
}
