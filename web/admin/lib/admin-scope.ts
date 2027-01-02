'use client';

import { useCallback, useEffect, useState } from 'react';
import apiClient from '@/lib/api';

export interface AdminMe {
    id: number;
    username: string;
    is_superuser: boolean;
    is_regional_admin: boolean;
    managed_state: string;
    managed_city: string;
}

export interface RegionOption {
    state: string;
    cities: string[];
}

export interface Scope {
    state: string;
    city: string;
    plan: string;
}

const STORAGE_KEY = 'admin_scope';
const EMPTY: Scope = { state: '', city: '', plan: '' };

let mePromise: Promise<AdminMe | null> | null = null;

/** The signed-in admin, fetched once per page load and shared by every caller. */
export function getAdminMe(): Promise<AdminMe | null> {
    if (!mePromise) {
        mePromise = apiClient
            .get('/services/admin/me/')
            .then((r) => r.data as AdminMe)
            .catch(() => {
                mePromise = null; // allow a retry after sign-in
                return null;
            });
    }
    return mePromise;
}

export function useAdminMe() {
    const [me, setMe] = useState<AdminMe | null>(null);
    useEffect(() => {
        getAdminMe().then(setMe);
    }, []);
    return me;
}

/** Query string for the admin API; empty values are left out. */
export function scopeQuery(scope: Partial<Scope>, extra: Record<string, string> = {}) {
    const params = new URLSearchParams();
    Object.entries({ ...scope, ...extra }).forEach(([key, value]) => {
        if (value) params.set(key, value);
    });
    const query = params.toString();
    return query ? `?${query}` : '';
}

/**
 * Region/plan selection shared across admin pages (remembered between pages).
 * Regional admins are locked to their assigned region; the backend enforces
 * the same rule, so this only keeps the UI honest.
 */
export function useAdminScope() {
    const [me, setMe] = useState<AdminMe | null>(null);
    const [regions, setRegions] = useState<RegionOption[]>([]);
    const [plans, setPlans] = useState<string[]>([]);
    const [scope, setScopeState] = useState<Scope>(EMPTY);
    const [ready, setReady] = useState(false);

    useEffect(() => {
        let saved: Scope = EMPTY;
        try {
            saved = { ...EMPTY, ...JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}') };
        } catch {
            saved = EMPTY;
        }
        Promise.all([getAdminMe(), apiClient.get('/services/admin/filters/').catch(() => null)]).then(
            ([admin, filters]) => {
                setMe(admin);
                setRegions(filters?.data?.regions || []);
                setPlans(filters?.data?.plans || []);
                if (admin?.is_regional_admin) {
                    saved = {
                        ...saved,
                        state: admin.managed_state,
                        city: admin.managed_city || (saved.state === admin.managed_state ? saved.city : ''),
                    };
                }
                setScopeState(saved);
                setReady(true);
            }
        );
    }, []);

    const setScope = useCallback((next: Partial<Scope>) => {
        setScopeState((prev) => {
            const merged = { ...prev, ...next };
            if (next.state !== undefined && next.state !== prev.state && next.city === undefined) {
                merged.city = ''; // a city belongs to its state
            }
            localStorage.setItem(STORAGE_KEY, JSON.stringify(merged));
            return merged;
        });
    }, []);

    const locked = Boolean(me?.is_regional_admin);
    const cityLocked = locked && Boolean(me?.managed_city);

    return { me, regions, plans, scope, setScope, ready, locked, cityLocked, query: scopeQuery(scope) };
}

export type AdminScopeState = ReturnType<typeof useAdminScope>;
