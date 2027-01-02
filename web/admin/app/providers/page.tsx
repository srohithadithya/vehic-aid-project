'use client';

import { Suspense, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
    Search, ShieldCheck, ShieldOff, Ban, RotateCcw, MapPin, Star, Loader2, Pencil, Check, X,
} from 'lucide-react';
import apiClient from '@/lib/api';
import { useAdminScope } from '@/lib/admin-scope';
import { INDIA_STATES } from '@/lib/india-states';
import { RegionFilter } from '@/components/region-filter';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

interface Provider {
    id: number;
    username: string;
    full_name: string;
    email: string;
    phone_number: string | null;
    city: string;
    state: string;
    is_verified: boolean;
    is_available: boolean;
    is_active: boolean;
    rating: number;
    jobs_completed: number;
    service_types: string[];
    date_joined: string;
}

type Status = 'all' | 'pending' | 'verified' | 'suspended';

const TABS: { key: Status; label: string }[] = [
    { key: 'all', label: 'All' },
    { key: 'pending', label: 'Awaiting verification' },
    { key: 'verified', label: 'Verified' },
    { key: 'suspended', label: 'Suspended' },
];

function ProvidersContent() {
    const params = useSearchParams();
    const focus = Number(params.get('focus')) || null;
    const initial = (params.get('status') as Status) || 'all';

    const adminScope = useAdminScope();
    const { ready, query, scope, locked, cityLocked } = adminScope;
    const [status, setStatus] = useState<Status>(TABS.some((t) => t.key === initial) ? initial : 'all');
    const [providers, setProviders] = useState<Provider[]>([]);
    const [loading, setLoading] = useState(true);
    const [search, setSearch] = useState('');
    const [busy, setBusy] = useState<number | null>(null);
    const [editing, setEditing] = useState<number | null>(null);
    const [draft, setDraft] = useState({ state: '', city: '' });
    const [message, setMessage] = useState<{ tone: 'ok' | 'error'; text: string } | null>(null);

    const load = async () => {
        setLoading(true);
        try {
            const sep = query ? '&' : '?';
            const url = `/services/admin/providers/${query}${status === 'all' ? '' : `${sep}status=${status}`}`;
            const res = await apiClient.get(url);
            setProviders(res.data);
        } catch {
            setMessage({ tone: 'error', text: 'Could not load providers.' });
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (ready) load();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [ready, query, status]);

    const update = async (p: Provider, body: Record<string, unknown>, done: string) => {
        setBusy(p.id);
        setMessage(null);
        try {
            const res = await apiClient.patch(`/services/admin/providers/${p.id}/`, body);
            setProviders((rows) => rows.map((r) => (r.id === p.id ? { ...r, ...res.data } : r)));
            setMessage({ tone: 'ok', text: `${p.username}: ${done}` });
            setEditing(null);
        } catch (e: any) {
            setMessage({ tone: 'error', text: e.response?.data?.error || 'Update failed.' });
        } finally {
            setBusy(null);
        }
    };

    const rows = useMemo(() => {
        const term = search.toLowerCase();
        const list = providers.filter((p) =>
            [p.username, p.full_name, p.email, p.city, p.phone_number].some((v) => (v || '').toLowerCase().includes(term))
        );
        // Bring the provider opened from a profile to the top.
        return focus ? [...list].sort((a, b) => Number(b.id === focus) - Number(a.id === focus)) : list;
    }, [providers, search, focus]);

    const pending = providers.filter((p) => !p.is_verified && p.is_active).length;

    return (
        <div className="space-y-6 p-8">
            <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                <div>
                    <h2 className="text-3xl font-bold tracking-tight text-foreground">Provider Administration</h2>
                    <p className="text-muted-foreground">
                        Verify new providers, suspend misconduct, and keep each provider in the right service region.
                    </p>
                </div>
                {status === 'all' && pending > 0 && (
                    <Button variant="outline" className="border-amber-500/40 text-amber-400" onClick={() => setStatus('pending')}>
                        <ShieldCheck className="mr-2 h-4 w-4" /> {pending} awaiting verification
                    </Button>
                )}
            </div>

            <div className="flex flex-col gap-4 rounded-2xl border border-white/5 bg-card/40 p-4 backdrop-blur-md lg:flex-row lg:items-center lg:justify-between">
                <RegionFilter scope={adminScope} />
                <div className="relative w-full max-w-xs">
                    <Search className="absolute left-2 top-2.5 h-4 w-4 text-muted-foreground" />
                    <Input
                        placeholder="Search name, email, city…"
                        className="pl-8"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                        aria-label="Search providers"
                    />
                </div>
            </div>

            <div className="flex flex-wrap gap-2" role="tablist" aria-label="Provider status">
                {TABS.map((t) => (
                    <Button
                        key={t.key}
                        size="sm"
                        variant="ghost"
                        role="tab"
                        aria-selected={status === t.key}
                        onClick={() => setStatus(t.key)}
                        className={status === t.key ? 'bg-primary text-primary-foreground hover:bg-primary/90' : 'text-muted-foreground'}
                    >
                        {t.label}
                    </Button>
                ))}
            </div>

            {message && (
                <p
                    role="status"
                    className={`rounded-lg px-4 py-2 text-sm ${message.tone === 'ok' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-destructive/10 text-destructive'}`}
                >
                    {message.text}
                </p>
            )}

            <Card className="glass-card">
                <CardContent className="p-0">
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>Provider</TableHead>
                                <TableHead>Region</TableHead>
                                <TableHead>Performance</TableHead>
                                <TableHead>Status</TableHead>
                                <TableHead className="text-right">Actions</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {loading ? (
                                <TableRow>
                                    <TableCell colSpan={5} className="h-24 text-center text-muted-foreground">
                                        <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Loading providers…
                                    </TableCell>
                                </TableRow>
                            ) : rows.length === 0 ? (
                                <TableRow>
                                    <TableCell colSpan={5} className="h-24 text-center text-muted-foreground">
                                        No providers match this view.
                                    </TableCell>
                                </TableRow>
                            ) : (
                                rows.map((p) => (
                                    <TableRow key={p.id} className={p.id === focus ? 'bg-primary/5' : ''}>
                                        <TableCell>
                                            <Link href={`/users/view?id=${p.id}`} className="font-medium hover:text-primary hover:underline">
                                                {p.full_name || p.username}
                                            </Link>
                                            <p className="text-xs text-muted-foreground">{p.email || p.phone_number || '—'}</p>
                                        </TableCell>
                                        <TableCell>
                                            {editing === p.id ? (
                                                <div className="flex items-center gap-2">
                                                    <Select
                                                        value={draft.state}
                                                        onValueChange={(v) => setDraft({ state: v, city: '' })}
                                                        disabled={locked}
                                                    >
                                                        <SelectTrigger className="h-8 w-[150px]" aria-label="State">
                                                            <SelectValue placeholder="State" />
                                                        </SelectTrigger>
                                                        <SelectContent>
                                                            {(locked ? [scope.state] : INDIA_STATES).map((s) => (
                                                                <SelectItem key={s} value={s}>{s}</SelectItem>
                                                            ))}
                                                        </SelectContent>
                                                    </Select>
                                                    <Input
                                                        className="h-8 w-[120px]"
                                                        placeholder="City"
                                                        value={draft.city}
                                                        disabled={cityLocked}
                                                        onChange={(e) => setDraft({ ...draft, city: e.target.value })}
                                                        aria-label="City"
                                                    />
                                                    <Button
                                                        size="icon"
                                                        variant="ghost"
                                                        className="h-8 w-8 text-emerald-400"
                                                        aria-label="Save region"
                                                        disabled={busy === p.id}
                                                        onClick={() => update(p, draft, 'region updated')}
                                                    >
                                                        <Check className="h-4 w-4" />
                                                    </Button>
                                                    <Button size="icon" variant="ghost" className="h-8 w-8" aria-label="Cancel" onClick={() => setEditing(null)}>
                                                        <X className="h-4 w-4" />
                                                    </Button>
                                                </div>
                                            ) : (
                                                <button
                                                    type="button"
                                                    className="group flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
                                                    onClick={() => {
                                                        setEditing(p.id);
                                                        setDraft({
                                                            state: p.state || (locked ? scope.state : ''),
                                                            city: p.city || (cityLocked ? scope.city : ''),
                                                        });
                                                    }}
                                                    aria-label={`Change region for ${p.username}`}
                                                >
                                                    <MapPin className="h-3 w-3" />
                                                    {[p.city, p.state].filter(Boolean).join(', ') || 'Not set'}
                                                    <Pencil className="h-3 w-3 opacity-0 transition-opacity group-hover:opacity-100" />
                                                </button>
                                            )}
                                        </TableCell>
                                        <TableCell className="text-sm">
                                            <span className="mr-3">{p.jobs_completed} jobs</span>
                                            <span className="inline-flex items-center gap-1 text-amber-400">
                                                <Star className="h-3 w-3 fill-current" /> {p.rating.toFixed(1)}
                                            </span>
                                        </TableCell>
                                        <TableCell>
                                            <div className="flex flex-wrap gap-1">
                                                {!p.is_active ? (
                                                    <Badge variant="destructive">Suspended</Badge>
                                                ) : p.is_verified ? (
                                                    <Badge>Verified</Badge>
                                                ) : (
                                                    <Badge variant="secondary" className="text-amber-400">Pending</Badge>
                                                )}
                                                {p.is_active && (
                                                    <Badge variant="outline" className={p.is_available ? 'text-emerald-400' : 'text-muted-foreground'}>
                                                        {p.is_available ? 'Online' : 'Offline'}
                                                    </Badge>
                                                )}
                                            </div>
                                        </TableCell>
                                        <TableCell className="text-right">
                                            <div className="flex justify-end gap-2">
                                                {p.is_active && (
                                                    <Button
                                                        size="sm"
                                                        variant="outline"
                                                        disabled={busy === p.id}
                                                        onClick={() => update(p, { is_verified: !p.is_verified },
                                                            p.is_verified ? 'verification removed' : 'verified')}
                                                        className={p.is_verified ? '' : 'border-emerald-500/40 text-emerald-400'}
                                                    >
                                                        {p.is_verified
                                                            ? <><ShieldOff className="mr-1 h-4 w-4" /> Unverify</>
                                                            : <><ShieldCheck className="mr-1 h-4 w-4" /> Verify</>}
                                                    </Button>
                                                )}
                                                <Button
                                                    size="sm"
                                                    variant="ghost"
                                                    disabled={busy === p.id}
                                                    className={p.is_active ? 'text-destructive hover:text-destructive' : 'text-emerald-400'}
                                                    onClick={() => {
                                                        if (p.is_active && !window.confirm(`Suspend ${p.username}? They will be signed out of new jobs until reactivated.`)) return;
                                                        update(p, { is_active: !p.is_active }, p.is_active ? 'suspended' : 'reactivated');
                                                    }}
                                                >
                                                    {p.is_active
                                                        ? <><Ban className="mr-1 h-4 w-4" /> Suspend</>
                                                        : <><RotateCcw className="mr-1 h-4 w-4" /> Reactivate</>}
                                                </Button>
                                            </div>
                                        </TableCell>
                                    </TableRow>
                                ))
                            )}
                        </TableBody>
                    </Table>
                </CardContent>
            </Card>
        </div>
    );
}

export default function ProvidersPage() {
    return (
        <Suspense fallback={<div className="p-8 text-muted-foreground">Loading…</div>}>
            <ProvidersContent />
        </Suspense>
    );
}
