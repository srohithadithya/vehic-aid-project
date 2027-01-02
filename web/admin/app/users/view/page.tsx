'use client';

import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import {
    ArrowLeft, Mail, Phone, MapPin, Calendar, Crown, Car, Star, Wallet, IndianRupee,
    CheckCircle2, XCircle, ShieldCheck, Briefcase, Loader2,
} from 'lucide-react';
import apiClient from '@/lib/api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

interface BookingRow {
    id: number;
    service_type: string;
    status: string;
    city: string;
    state: string;
    created_at: string;
}

interface UserDetail {
    id: number;
    username: string;
    full_name: string;
    email: string;
    phone_number: string | null;
    role: 'CUSTOMER' | 'PROVIDER' | 'ADMIN';
    is_active: boolean;
    date_joined: string;
    city?: string;
    state?: string;
    plan?: string;
    vehicles?: number;
    is_verified?: boolean;
    is_available?: boolean;
    service_types?: string[];
    stats?: Record<string, number>;
    recent_bookings?: BookingRow[];
    recent_jobs?: BookingRow[];
    recent_payments?: { id: number; amount: number; status: string; created_at: string }[];
}

const rupees = (n = 0) => `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
const label = (s: string) => s.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());

function statusVariant(status: string): 'default' | 'secondary' | 'destructive' | 'outline' {
    if (status === 'COMPLETED' || status === 'SUCCESS') return 'default';
    if (status === 'CANCELLED' || status === 'FAILED') return 'destructive';
    return 'secondary';
}

function Metric({ icon: Icon, title, value, tone }: { icon: any; title: string; value: string | number; tone: string }) {
    return (
        <Card className="glass-card">
            <CardContent className="flex items-center gap-4 p-5">
                <div className={`rounded-xl bg-white/5 p-3 ${tone}`}>
                    <Icon className="h-5 w-5" />
                </div>
                <div>
                    <p className="text-sm text-muted-foreground">{title}</p>
                    <p className="text-2xl font-bold text-foreground">{value}</p>
                </div>
            </CardContent>
        </Card>
    );
}

function History({ title, rows }: { title: string; rows: BookingRow[] }) {
    return (
        <Card className="glass-card">
            <CardHeader>
                <CardTitle>{title}</CardTitle>
                <CardDescription>Latest 10</CardDescription>
            </CardHeader>
            <CardContent>
                {rows.length === 0 ? (
                    <p className="py-6 text-center text-sm text-muted-foreground">Nothing here yet.</p>
                ) : (
                    <Table>
                        <TableHeader>
                            <TableRow>
                                <TableHead>#</TableHead>
                                <TableHead>Service</TableHead>
                                <TableHead>Region</TableHead>
                                <TableHead>Status</TableHead>
                                <TableHead className="text-right">Date</TableHead>
                            </TableRow>
                        </TableHeader>
                        <TableBody>
                            {rows.map((r) => (
                                <TableRow key={r.id}>
                                    <TableCell className="text-muted-foreground">{r.id}</TableCell>
                                    <TableCell>{label(r.service_type)}</TableCell>
                                    <TableCell className="text-muted-foreground">
                                        {[r.city, r.state].filter(Boolean).join(', ') || '—'}
                                    </TableCell>
                                    <TableCell><Badge variant={statusVariant(r.status)}>{label(r.status)}</Badge></TableCell>
                                    <TableCell className="text-right text-muted-foreground">
                                        {new Date(r.created_at).toLocaleDateString()}
                                    </TableCell>
                                </TableRow>
                            ))}
                        </TableBody>
                    </Table>
                )}
            </CardContent>
        </Card>
    );
}

function UserDetailContent() {
    const id = useSearchParams().get('id');
    const [user, setUser] = useState<UserDetail | null>(null);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        if (!id) return;
        apiClient
            .get(`/services/admin/users/${id}/`)
            .then((r) => setUser(r.data))
            .catch((e) => setError(e.response?.status === 404 ? 'User not found or outside your region.' : 'Could not load this user.'));
    }, [id]);

    if (!id) return <p className="p-8 text-muted-foreground">No user selected.</p>;
    if (error) return <p className="p-8 text-destructive">{error}</p>;
    if (!user) {
        return (
            <div className="flex h-64 items-center justify-center text-muted-foreground">
                <Loader2 className="mr-2 h-5 w-5 animate-spin" /> Loading profile…
            </div>
        );
    }

    const s = user.stats || {};
    const region = [user.city, user.state].filter(Boolean).join(', ');

    return (
        <div className="space-y-8 p-8">
            <Link href="/users" className="inline-flex items-center gap-2 text-sm text-muted-foreground hover:text-foreground">
                <ArrowLeft className="h-4 w-4" /> Back to users
            </Link>

            {/* Profile header */}
            <div className="flex flex-col gap-6 rounded-2xl border border-white/5 bg-card/40 p-6 shadow-2xl backdrop-blur-md md:flex-row md:items-center">
                <Avatar className="h-20 w-20">
                    <AvatarImage src={`https://api.dicebear.com/7.x/initials/svg?seed=${user.username}`} alt="" />
                    <AvatarFallback>{user.username.substring(0, 2).toUpperCase()}</AvatarFallback>
                </Avatar>
                <div className="flex-1 space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-3xl font-bold tracking-tight text-foreground">{user.full_name || user.username}</h2>
                        <Badge variant="outline">{user.role}</Badge>
                        <Badge variant={user.is_active ? 'default' : 'destructive'}>{user.is_active ? 'Active' : 'Suspended'}</Badge>
                        {user.role === 'PROVIDER' && (
                            <Badge variant={user.is_verified ? 'default' : 'secondary'}>
                                {user.is_verified ? 'Verified' : 'Unverified'}
                            </Badge>
                        )}
                    </div>
                    <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted-foreground">
                        <span className="flex items-center gap-1"><Mail className="h-4 w-4" /> {user.email || '—'}</span>
                        <span className="flex items-center gap-1"><Phone className="h-4 w-4" /> {user.phone_number || '—'}</span>
                        <span className="flex items-center gap-1"><MapPin className="h-4 w-4" /> {region || 'Region unknown'}</span>
                        <span className="flex items-center gap-1"><Calendar className="h-4 w-4" /> Joined {new Date(user.date_joined).toLocaleDateString()}</span>
                    </div>
                    {user.role === 'PROVIDER' && user.service_types && user.service_types.length > 0 && (
                        <div className="flex flex-wrap gap-2 pt-1">
                            {user.service_types.map((t) => <Badge key={t} variant="secondary">{label(t)}</Badge>)}
                        </div>
                    )}
                </div>
                {user.role === 'PROVIDER' && (
                    <Link
                        href={`/providers?focus=${user.id}`}
                        className="inline-flex items-center gap-2 rounded-lg border border-primary/40 bg-primary/10 px-4 py-2 text-sm text-primary hover:bg-primary/20"
                    >
                        <ShieldCheck className="h-4 w-4" /> Manage provider
                    </Link>
                )}
            </div>

            {user.role === 'CUSTOMER' && (
                <>
                    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                        <Metric icon={IndianRupee} title="Total spend" value={rupees(s.total_spend)} tone="text-emerald-400" />
                        <Metric icon={Briefcase} title="Bookings" value={`${s.completed ?? 0} / ${s.bookings ?? 0} done`} tone="text-blue-400" />
                        <Metric icon={Crown} title="Plan" value={label(user.plan || 'FREE')} tone="text-amber-400" />
                        <Metric icon={Car} title="Vehicles" value={user.vehicles ?? 0} tone="text-purple-400" />
                    </div>
                    <div className="grid gap-6 lg:grid-cols-3">
                        <div className="lg:col-span-2"><History title="Bookings" rows={user.recent_bookings || []} /></div>
                        <Card className="glass-card">
                            <CardHeader>
                                <CardTitle>Payments</CardTitle>
                                <CardDescription>Latest 10</CardDescription>
                            </CardHeader>
                            <CardContent className="space-y-3">
                                {(user.recent_payments || []).length === 0 && (
                                    <p className="py-6 text-center text-sm text-muted-foreground">No payments yet.</p>
                                )}
                                {(user.recent_payments || []).map((p) => (
                                    <div key={p.id} className="flex items-center justify-between border-b border-white/5 pb-3 last:border-0">
                                        <div className="flex items-center gap-2">
                                            {p.status === 'SUCCESS'
                                                ? <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                                                : <XCircle className="h-4 w-4 text-muted-foreground" />}
                                            <span className="text-sm text-muted-foreground">{new Date(p.created_at).toLocaleDateString()}</span>
                                        </div>
                                        <span className="font-semibold text-foreground">{rupees(p.amount)}</span>
                                    </div>
                                ))}
                            </CardContent>
                        </Card>
                    </div>
                </>
            )}

            {user.role === 'PROVIDER' && (
                <>
                    <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                        <Metric icon={Briefcase} title="Jobs completed" value={`${s.jobs_completed ?? 0} / ${s.jobs_total ?? 0}`} tone="text-blue-400" />
                        <Metric icon={Star} title={`Rating (${s.reviews ?? 0} reviews)`} value={(s.rating ?? 0).toFixed(1)} tone="text-amber-400" />
                        <Metric icon={IndianRupee} title="Total earnings" value={rupees(s.total_earnings)} tone="text-emerald-400" />
                        <Metric icon={Wallet} title="Unsettled balance" value={rupees(s.unsettled_balance)} tone="text-purple-400" />
                    </div>
                    <p className="text-sm text-muted-foreground">Withdrawn to bank so far: {rupees(s.total_withdrawn)}</p>
                    <History title="Jobs" rows={user.recent_jobs || []} />
                </>
            )}
        </div>
    );
}

export default function UserDetailPage() {
    return (
        <Suspense fallback={<div className="p-8 text-muted-foreground">Loading…</div>}>
            <UserDetailContent />
        </Suspense>
    );
}
