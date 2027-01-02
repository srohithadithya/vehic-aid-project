'use client';

import { Lock, MapPin, Crown, X } from 'lucide-react';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Button } from '@/components/ui/button';
import type { AdminScopeState } from '@/lib/admin-scope';

const ALL = '__all';

interface RegionFilterProps {
    scope: AdminScopeState;
    showPlan?: boolean;
}

/** State → city (→ plan) filter. Regional admins see their assigned region locked. */
export function RegionFilter({ scope, showPlan = false }: RegionFilterProps) {
    const { regions, plans, scope: value, setScope, locked, cityLocked, ready } = scope;
    const cities = regions.find((r) => r.state === value.state)?.cities || [];
    const hasFilter = !locked && Boolean(value.state || value.city || value.plan);

    if (!ready) {
        return <div className="h-10 w-full max-w-xl rounded-lg bg-white/5 animate-pulse" aria-hidden />;
    }

    return (
        <div className="flex flex-wrap items-center gap-3" role="group" aria-label="Region filters">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
                {locked ? <Lock className="h-4 w-4 text-amber-400" /> : <MapPin className="h-4 w-4 text-primary" />}
                <span className="hidden sm:inline">{locked ? 'Your region' : 'Region'}</span>
            </div>

            <Select
                value={value.state || ALL}
                onValueChange={(v) => setScope({ state: v === ALL ? '' : v })}
                disabled={locked}
            >
                <SelectTrigger className="w-[180px]" aria-label="State">
                    <SelectValue placeholder="All states" />
                </SelectTrigger>
                <SelectContent>
                    {!locked && <SelectItem value={ALL}>All states</SelectItem>}
                    {regions.map((r) => (
                        <SelectItem key={r.state} value={r.state}>{r.state}</SelectItem>
                    ))}
                    {locked && value.state && !regions.some((r) => r.state === value.state) && (
                        <SelectItem value={value.state}>{value.state}</SelectItem>
                    )}
                </SelectContent>
            </Select>

            <Select
                value={value.city || ALL}
                onValueChange={(v) => setScope({ city: v === ALL ? '' : v })}
                disabled={!value.state || cityLocked}
            >
                <SelectTrigger className="w-[160px]" aria-label="City">
                    <SelectValue placeholder="All cities" />
                </SelectTrigger>
                <SelectContent>
                    {!cityLocked && <SelectItem value={ALL}>All cities</SelectItem>}
                    {cities.map((c) => (
                        <SelectItem key={c} value={c}>{c}</SelectItem>
                    ))}
                    {value.city && !cities.includes(value.city) && (
                        <SelectItem value={value.city}>{value.city}</SelectItem>
                    )}
                </SelectContent>
            </Select>

            {showPlan && (
                <Select value={value.plan || ALL} onValueChange={(v) => setScope({ plan: v === ALL ? '' : v })}>
                    <SelectTrigger className="w-[160px]" aria-label="Subscription plan">
                        <Crown className="mr-1 h-4 w-4 text-amber-400" />
                        <SelectValue placeholder="All plans" />
                    </SelectTrigger>
                    <SelectContent>
                        <SelectItem value={ALL}>All plans</SelectItem>
                        {plans.map((p) => (
                            <SelectItem key={p} value={p}>{p.charAt(0) + p.slice(1).toLowerCase()}</SelectItem>
                        ))}
                    </SelectContent>
                </Select>
            )}

            {hasFilter && (
                <Button
                    variant="ghost"
                    size="sm"
                    className="text-muted-foreground hover:text-foreground"
                    onClick={() => setScope({ state: '', city: '', plan: '' })}
                >
                    <X className="mr-1 h-4 w-4" /> Clear
                </Button>
            )}
        </div>
    );
}
