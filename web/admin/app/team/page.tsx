'use client';

import { useEffect, useState } from 'react';
import { Globe2, Lock, Loader2, MapPin, ShieldCheck } from 'lucide-react';
import apiClient from '@/lib/api';
import { useAdminMe } from '@/lib/admin-scope';
import { INDIA_STATES } from '@/lib/india-states';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

interface Member {
    id: number;
    username: string;
    email: string;
    is_superuser: boolean;
    is_active: boolean;
    managed_state: string;
    managed_city: string;
}

const NATIONAL = '__national';

export default function TeamPage() {
    const me = useAdminMe();
    const [team, setTeam] = useState<Member[] | null>(null);
    const [drafts, setDrafts] = useState<Record<number, { state: string; city: string }>>({});
    const [busy, setBusy] = useState<number | null>(null);
    const [message, setMessage] = useState<{ tone: 'ok' | 'error'; text: string } | null>(null);

    useEffect(() => {
        if (!me?.is_superuser) return;
        apiClient.get('/services/admin/team/').then((r) => {
            setTeam(r.data);
            setDrafts(Object.fromEntries(r.data.map((m: Member) => [m.id, { state: m.managed_state, city: m.managed_city }])));
        });
    }, [me]);

    if (me && !me.is_superuser) {
        return (
            <div className="flex h-[60vh] flex-col items-center justify-center gap-3 text-center text-muted-foreground">
                <Lock className="h-10 w-10" />
                <p className="text-lg font-medium text-foreground">Super admins only</p>
                <p className="max-w-sm text-sm">Ask a super admin to change admin regions.</p>
            </div>
        );
    }

    const save = async (m: Member) => {
        const d = drafts[m.id];
        setBusy(m.id);
        setMessage(null);
        try {
            const res = await apiClient.patch(`/services/admin/team/${m.id}/`, {
                managed_state: d.state,
                managed_city: d.state ? d.city : '',
            });
            setTeam((rows) => rows!.map((r) => (r.id === m.id ? res.data : r)));
            const where = [res.data.managed_city, res.data.managed_state].filter(Boolean).join(', ');
            setMessage({ tone: 'ok', text: `${m.username} now manages ${where || 'all of India'}.` });
        } catch (e: any) {
            setMessage({ tone: 'error', text: e.response?.data?.error || 'Could not save.' });
        } finally {
            setBusy(null);
        }
    };

    return (
        <div className="space-y-6 p-8">
            <div>
                <h2 className="text-3xl font-bold tracking-tight text-foreground">Admin Team & Regions</h2>
                <p className="text-muted-foreground">
                    Give each admin a territory. Regional admins only see and manage bookings, payments,
                    customers and providers inside their region.
                </p>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
                <Card className="glass-card">
                    <CardContent className="flex items-start gap-3 p-5">
                        <Globe2 className="mt-0.5 h-5 w-5 text-primary" />
                        <div className="text-sm">
                            <p className="font-medium text-foreground">National admin</p>
                            <p className="text-muted-foreground">No region set. Sees everything and can filter by any region.</p>
                        </div>
                    </CardContent>
                </Card>
                <Card className="glass-card">
                    <CardContent className="flex items-start gap-3 p-5">
                        <MapPin className="mt-0.5 h-5 w-5 text-amber-400" />
                        <div className="text-sm">
                            <p className="font-medium text-foreground">Regional admin</p>
                            <p className="text-muted-foreground">
                                Locked to a state (and optionally a city). National reports such as IoT fleet and
                                subscription analytics are hidden.
                            </p>
                        </div>
                    </CardContent>
                </Card>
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
                <CardHeader>
                    <CardTitle>Staff accounts</CardTitle>
                    <CardDescription>New staff accounts are created in the Django admin; assign their region here.</CardDescription>
                </CardHeader>
                <CardContent className="p-0">
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>Admin</TableHead>
                                <TableHead>Access</TableHead>
                                <TableHead>State</TableHead>
                                <TableHead>City</TableHead>
                                <TableHead className="text-right" />
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {!team ? (
                                <TableRow>
                                    <TableCell colSpan={5} className="h-24 text-center text-muted-foreground">
                                        <Loader2 className="mr-2 inline h-4 w-4 animate-spin" /> Loading team…
                                    </TableCell>
                                </TableRow>
                            ) : (
                                team.map((m) => {
                                    const d = drafts[m.id] || { state: '', city: '' };
                                    const changed = d.state !== m.managed_state || (d.state && d.city !== m.managed_city);
                                    return (
                                        <TableRow key={m.id}>
                                            <TableCell>
                                                <p className="font-medium">{m.username}</p>
                                                <p className="text-xs text-muted-foreground">{m.email}</p>
                                            </TableCell>
                                            <TableCell>
                                                {m.is_superuser ? (
                                                    <Badge><ShieldCheck className="mr-1 h-3 w-3" /> Super admin</Badge>
                                                ) : m.managed_state ? (
                                                    <Badge variant="secondary" className="text-amber-400">Regional</Badge>
                                                ) : (
                                                    <Badge variant="outline">National</Badge>
                                                )}
                                            </TableCell>
                                            <TableCell>
                                                {m.is_superuser ? (
                                                    <span className="text-sm text-muted-foreground">All of India</span>
                                                ) : (
                                                    <Select
                                                        value={d.state || NATIONAL}
                                                        onValueChange={(v) =>
                                                            setDrafts({ ...drafts, [m.id]: { state: v === NATIONAL ? '' : v, city: '' } })
                                                        }
                                                    >
                                                        <SelectTrigger className="w-[190px]" aria-label={`State for ${m.username}`}>
                                                            <SelectValue />
                                                        </SelectTrigger>
                                                        <SelectContent>
                                                            <SelectItem value={NATIONAL}>National (no limit)</SelectItem>
                                                            {INDIA_STATES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                                                        </SelectContent>
                                                    </Select>
                                                )}
                                            </TableCell>
                                            <TableCell>
                                                {!m.is_superuser && (
                                                    <Input
                                                        className="w-[150px]"
                                                        placeholder={d.state ? 'Whole state' : '—'}
                                                        value={d.city}
                                                        disabled={!d.state}
                                                        onChange={(e) => setDrafts({ ...drafts, [m.id]: { ...d, city: e.target.value } })}
                                                        aria-label={`City for ${m.username}`}
                                                    />
                                                )}
                                            </TableCell>
                                            <TableCell className="text-right">
                                                {!m.is_superuser && (
                                                    <Button size="sm" disabled={!changed || busy === m.id} onClick={() => save(m)}>
                                                        {busy === m.id ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Save'}
                                                    </Button>
                                                )}
                                            </TableCell>
                                        </TableRow>
                                    );
                                })
                            )}
                        </TableBody>
                    </Table>
                </CardContent>
            </Card>
        </div>
    );
}
