'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Trophy, Star, MapPin } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';

export interface LeaderboardData {
    top_customers: { id: number; username: string; spend: number; bookings: number }[];
    top_providers: {
        id: number; username: string; jobs: number; earnings: number; rating: number; city: string; state: string;
    }[];
}

type ProviderSort = 'jobs' | 'rating' | 'earnings';

const rupees = (n: number) => `₹${n.toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;

function Rank({ i }: { i: number }) {
    const medal = ['text-amber-400', 'text-slate-300', 'text-orange-400'][i];
    return (
        <span className={`w-6 text-center text-sm font-bold ${medal || 'text-muted-foreground'}`}>
            {i < 3 ? <Trophy className="mx-auto h-4 w-4" aria-label={`Rank ${i + 1}`} /> : i + 1}
        </span>
    );
}

function Empty({ text }: { text: string }) {
    return <p className="py-8 text-center text-sm text-muted-foreground">{text}</p>;
}

export function TopCustomers({ data }: { data: LeaderboardData | null }) {
    return (
        <Card className="glass-card h-full">
            <CardHeader>
                <CardTitle>Top Customers</CardTitle>
                <CardDescription>Ranked by total spend in this view</CardDescription>
            </CardHeader>
            <CardContent className="space-y-1">
                {!data?.top_customers.length && <Empty text="No paid bookings yet." />}
                {data?.top_customers.map((c, i) => (
                    <Link
                        key={c.id}
                        href={`/users/view?id=${c.id}`}
                        className="flex items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/5"
                    >
                        <Rank i={i} />
                        <span className="flex-1 truncate font-medium text-foreground">{c.username}</span>
                        <span className="text-xs text-muted-foreground">{c.bookings} paid</span>
                        <span className="w-24 text-right font-semibold text-emerald-400">{rupees(c.spend)}</span>
                    </Link>
                ))}
            </CardContent>
        </Card>
    );
}

export function TopProviders({ data }: { data: LeaderboardData | null }) {
    const [sort, setSort] = useState<ProviderSort>('jobs');
    const rows = [...(data?.top_providers || [])].sort((a, b) => b[sort] - a[sort]);

    return (
        <Card className="glass-card h-full">
            <CardHeader className="flex flex-row items-start justify-between gap-4 space-y-0">
                <div>
                    <CardTitle>Top Providers</CardTitle>
                    <CardDescription>Completed jobs, rating and earnings</CardDescription>
                </div>
                <div className="flex rounded-lg bg-white/5 p-1" role="tablist" aria-label="Sort providers by">
                    {(['jobs', 'rating', 'earnings'] as ProviderSort[]).map((key) => (
                        <Button
                            key={key}
                            size="sm"
                            variant="ghost"
                            role="tab"
                            aria-selected={sort === key}
                            onClick={() => setSort(key)}
                            className={`h-7 px-3 text-xs capitalize ${sort === key ? 'bg-primary text-primary-foreground hover:bg-primary/90' : 'text-muted-foreground'}`}
                        >
                            {key}
                        </Button>
                    ))}
                </div>
            </CardHeader>
            <CardContent className="space-y-1">
                {!rows.length && <Empty text="No completed jobs yet." />}
                {rows.map((p, i) => (
                    <Link
                        key={p.id}
                        href={`/users/view?id=${p.id}`}
                        className="flex items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-white/5"
                    >
                        <Rank i={i} />
                        <div className="min-w-0 flex-1">
                            <p className="truncate font-medium text-foreground">{p.username}</p>
                            {(p.city || p.state) && (
                                <p className="flex items-center gap-1 truncate text-xs text-muted-foreground">
                                    <MapPin className="h-3 w-3" /> {[p.city, p.state].filter(Boolean).join(', ')}
                                </p>
                            )}
                        </div>
                        <span className="w-14 text-right text-sm text-foreground">{p.jobs} jobs</span>
                        <span className="flex w-12 items-center justify-end gap-1 text-sm text-amber-400">
                            <Star className="h-3 w-3 fill-current" /> {p.rating.toFixed(1)}
                        </span>
                        <span className="w-24 text-right font-semibold text-emerald-400">{rupees(p.earnings)}</span>
                    </Link>
                ))}
            </CardContent>
        </Card>
    );
}
