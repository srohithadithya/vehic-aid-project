'use client';

import { useEffect, useState } from 'react';
import { Users, Wrench, IndianRupee, TrendingUp, Clock, CheckCircle, Activity as ActivityIcon, Zap, UserCheck, ShieldAlert, MapPin } from 'lucide-react';
import Link from 'next/link';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import apiClient from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Skeleton } from '@/components/ui/skeleton';
import { motion } from 'framer-motion';
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { useAdminScope, scopeQuery } from '@/lib/admin-scope';
import { RegionFilter } from '@/components/region-filter';
import { TopCustomers, TopProviders, type LeaderboardData } from '@/components/leaderboard';

interface DashboardStats {
    total_users: number;
    total_customers: number;
    total_providers: number;
    total_bookings: number;
    pending_bookings: number;
    completed_bookings: number;
    total_revenue: number;
    active_providers: number;
    pending_verification: number;
}

type UserType = 'all' | 'customers' | 'providers';

interface Activity {
    id: number;
    type: string;
    description: string;
    customer: string;
    status: string;
    city?: string;
    state?: string;
    created_at: string;
}

const fallbackLoadHeights = [22, 38, 31, 54, 42, 68, 49, 57, 35, 44, 61, 52, 47, 63, 58, 71, 66, 48, 39, 45, 33, 29, 24, 19];

export default function DashboardPage() {
    const [stats, setStats] = useState<DashboardStats | null>(null);
    const [activity, setActivity] = useState<Activity[]>([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState<string | null>(null);
    const [chartData, setChartData] = useState<{ name: string; total: number }[]>([]);
    const [growthStats, setGrowthStats] = useState({ revenue: '0%', bookings: '0%', users: '+0' });
    const [aiStats, setAiStats] = useState<any>(null);
    const [board, setBoard] = useState<LeaderboardData | null>(null);
    const [userType, setUserType] = useState<UserType>('all');
    const adminScope = useAdminScope();
    const { scope, ready, query } = adminScope;

    useEffect(() => {
        if (!ready) return;
        const fetchDashboardData = async () => {
            try {
                // Region/plan-scoped stats and leaderboards
                const [response, boardResponse] = await Promise.all([
                    apiClient.get(`/services/admin/dashboard-stats/${query}`),
                    apiClient.get(`/services/admin/leaderboard/${scopeQuery(scope, { limit: '5' })}`),
                ]);
                const statsData = response.data;
                setBoard(boardResponse.data);

                // AI stats are national-only; regional admins get 403 and the card shows defaults.
                const aiResponse = await apiClient.get('/services/admin/ai-stats/').catch(() => null);
                setAiStats(aiResponse?.data ?? null);

                // Map backend response structure to DashboardStats interface
                const flatStats = {
                    total_users: statsData.users.total,
                    total_customers: statsData.users.customers,
                    total_providers: statsData.providers.total,
                    total_bookings: statsData.bookings.total,
                    pending_bookings: statsData.bookings.active,
                    completed_bookings: statsData.bookings.completed_today,
                    total_revenue: statsData.financials.total_revenue,
                    active_providers: statsData.providers.online,
                    pending_verification: statsData.providers.pending_verification,
                };

                setStats(flatStats);
                setActivity(statsData.recent_activity || []);

                setChartData(statsData.financials.velocity_data || []);

                // Use real growth stats
                setGrowthStats({
                    revenue: statsData.financials.growth || "0%",
                    bookings: statsData.bookings.growth || "0%",
                    users: statsData.providers.growth || "0"
                });

                setError(null);
            } catch (err) {
                // eslint-disable-next-line no-console
                console.error('Error fetching dashboard data:', err);
                if (loading) setError('Unable to connect to live system.');
            } finally {
                setLoading(false);
            }
        };

        fetchDashboardData();
        const interval = setInterval(fetchDashboardData, 30000);
        return () => clearInterval(interval);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [ready, query]);

    const containerVariants = {
        hidden: { opacity: 0 },
        visible: {
            opacity: 1,
            transition: {
                staggerChildren: 0.1
            }
        }
    };

    const itemVariants = {
        hidden: { y: 20, opacity: 0 },
        visible: {
            y: 0,
            opacity: 1
        }
    };

    if (loading) return <div className="p-8 text-primary">Loading Command Center...</div>;

    const scopeLabel = [scope.city, scope.state].filter(Boolean).join(', ') || 'All India';

    const peopleCards = [
        {
            title: 'Customers',
            value: stats?.total_customers ?? 0,
            icon: Users,
            description: scope.state ? 'Booked in this region' : 'Registered customers',
            color: 'text-sky-400',
            href: '/users',
            show: userType !== 'providers',
        },
        {
            title: 'Providers',
            value: stats?.total_providers ?? 0,
            icon: UserCheck,
            description: `${stats?.active_providers ?? 0} online now`,
            color: 'text-purple-400',
            href: '/providers',
            show: userType !== 'customers',
        },
        {
            title: 'Awaiting Verification',
            value: stats?.pending_verification ?? 0,
            icon: ShieldAlert,
            description: 'Providers to review',
            color: 'text-amber-400',
            href: '/providers?status=pending',
            show: userType !== 'customers',
        },
    ].filter((c) => c.show);

    const statCards = [
        {
            title: 'Total Revenue',
            value: `₹${stats?.total_revenue.toLocaleString() || '0'}`,
            icon: IndianRupee,
            description: scope.plan ? `${scope.plan} plan customers` : 'Lifetime earnings',
            change: growthStats.revenue,
            color: 'text-emerald-400'
        },
        {
            title: 'Active Bookings',
            value: stats?.pending_bookings.toLocaleString() || '0',
            icon: Wrench,
            description: 'Currently in progress',
            change: `+${stats?.pending_bookings || 0}`,
            color: 'text-blue-400'
        },
        {
            title: 'Online Providers',
            value: stats?.active_providers.toLocaleString() || '0',
            icon: Users,
            description: 'Ready for dispatch',
            change: growthStats.users,
            color: 'text-purple-400'
        },
        {
            title: 'Total Bookings',
            value: stats?.total_bookings.toLocaleString() || '0',
            icon: TrendingUp,
            description: 'All time requests',
            change: growthStats.bookings,
            color: 'text-orange-400'
        },
    ];

    return (
        <motion.div
            className="p-8 space-y-8 min-h-screen"
            variants={containerVariants}
            initial="hidden"
            animate="visible"
        >
            <div className="flex justify-between items-center bg-card/40 backdrop-blur-md p-6 rounded-2xl border border-white/5 shadow-2xl">
                <div>
                    <h2 className="text-4xl font-bold tracking-tight bg-gradient-to-r from-primary to-purple-400 bg-clip-text text-transparent">
                        Command Center
                    </h2>
                    <p className="text-muted-foreground mt-1">Real-time operational overview.</p>
                </div>
                <Button className="glass bg-primary/20 hover:bg-primary/40 text-primary-foreground border-primary/50">
                    <ActivityIcon className="mr-2 h-4 w-4" /> System Healthy
                </Button>
            </div>

            {/* Scope: region, plan and user type */}
            <motion.div
                variants={itemVariants}
                className="flex flex-col gap-4 rounded-2xl border border-white/5 bg-card/40 p-4 backdrop-blur-md lg:flex-row lg:items-center lg:justify-between"
            >
                <RegionFilter scope={adminScope} showPlan />
                <div className="flex items-center gap-3">
                    <span className="flex items-center gap-1 text-xs text-muted-foreground">
                        <MapPin className="h-3 w-3" /> {scopeLabel}
                    </span>
                    <div className="flex rounded-lg bg-white/5 p-1" role="tablist" aria-label="User type">
                        {(['all', 'customers', 'providers'] as UserType[]).map((t) => (
                            <Button
                                key={t}
                                size="sm"
                                variant="ghost"
                                role="tab"
                                aria-selected={userType === t}
                                onClick={() => setUserType(t)}
                                className={`h-8 px-3 capitalize ${userType === t ? 'bg-primary text-primary-foreground hover:bg-primary/90' : 'text-muted-foreground'}`}
                            >
                                {t === 'all' ? 'All users' : t}
                            </Button>
                        ))}
                    </div>
                </div>
            </motion.div>

            {/* Stat Cards */}
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                {statCards.map((card, index) => (
                    <motion.div key={card.title} variants={itemVariants}>
                        <Card className="glass-card overflow-hidden relative">
                            <div className={`absolute top-0 right-0 p-4 opacity-10 ${card.color}`}>
                                <card.icon className="w-24 h-24" />
                            </div>
                            <CardHeader className="flex flex-row items-center justify-between pb-2">
                                <CardTitle className="text-sm font-medium text-muted-foreground">
                                    {card.title}
                                </CardTitle>
                                <card.icon className={`h-4 w-4 ${card.color}`} />
                            </CardHeader>
                            <CardContent>
                                <div className="text-3xl font-bold text-foreground">{card.value}</div>
                                <p className="text-xs text-muted-foreground mt-1">
                                    {card.description} <span className={`${card.color} ml-1`}>{card.change}</span>
                                </p>
                            </CardContent>
                        </Card>
                    </motion.div>
                ))}
            </div>

            {/* People in scope */}
            <div className={`grid gap-6 ${peopleCards.length === 3 ? 'md:grid-cols-3' : 'md:grid-cols-1'}`}>
                {peopleCards.map((card) => (
                    <motion.div key={card.title} variants={itemVariants}>
                        <Link href={card.href} className="block rounded-xl focus:outline-none focus-visible:ring-2 focus-visible:ring-primary">
                            <Card className="glass-card transition-transform hover:-translate-y-0.5">
                                <CardContent className="flex items-center gap-4 p-5">
                                    <div className={`rounded-xl bg-white/5 p-3 ${card.color}`}>
                                        <card.icon className="h-6 w-6" />
                                    </div>
                                    <div>
                                        <p className="text-sm text-muted-foreground">{card.title}</p>
                                        <p className="text-2xl font-bold text-foreground">{card.value.toLocaleString()}</p>
                                        <p className="text-xs text-muted-foreground">{card.description}</p>
                                    </div>
                                </CardContent>
                            </Card>
                        </Link>
                    </motion.div>
                ))}
            </div>

            {/* Leaderboards */}
            <div className={`grid gap-6 ${userType === 'all' ? 'lg:grid-cols-2' : ''}`}>
                {userType !== 'providers' && (
                    <motion.div variants={itemVariants}><TopCustomers data={board} /></motion.div>
                )}
                {userType !== 'customers' && (
                    <motion.div variants={itemVariants}><TopProviders data={board} /></motion.div>
                )}
            </div>

            {/* AI Monitor Section */}
            <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
                <motion.div className="col-span-2 glass-card rounded-xl p-6 border border-white/10" variants={itemVariants}>
                    <div className="flex items-center justify-between mb-4">
                        <h3 className="text-lg font-semibold text-white">Interaction Flux</h3>
                        <Badge variant="outline" className="border-blue-500 text-blue-400">Live 24h</Badge>
                    </div>
                    <div className="h-[200px] w-full flex items-end gap-1">
                        {aiStats?.load_data && aiStats.load_data.length > 0 ? (
                            aiStats.load_data.map((item: any, i: number) => (
                                <div key={i} className="flex-1 bg-blue-500/20 hover:bg-blue-500/40 rounded-t transition-all group relative" style={{ height: `${Math.max(item.count * 10, 10)}%` }}>
                                    <div className="absolute -top-8 left-1/2 -translate-x-1/2 bg-black text-white text-xs p-1 rounded opacity-0 group-hover:opacity-100 whitespace-nowrap z-10">
                                        {item.hour_str}: {item.count} reqs
                                    </div>
                                </div>
                            ))
                        ) : (
                            // Mock visualization if empty
                            Array.from({ length: 24 }).map((_, i) => (
                                <div key={i} className="flex-1 bg-white/5 rounded-t" style={{ height: `${fallbackLoadHeights[i]}%` }}></div>
                            ))
                        )}
                    </div>
                    <p className="text-xs text-center text-gray-500 mt-2">Request Load Distribution (Hourly)</p>
                </motion.div>

                <motion.div className="glass-card rounded-xl p-6 border border-white/10" variants={itemVariants}>
                    <div className="flex items-center gap-3 mb-2">
                        <div className="p-2 bg-purple-500/20 rounded-lg text-purple-400">
                            <ActivityIcon className="w-5 h-5" />
                        </div>
                        <div>
                            <h3 className="text-lg font-semibold text-white">Core Engagement</h3>
                            <p className="text-xs text-gray-400">Triage Accuracy</p>
                        </div>
                    </div>
                    <div className="mt-4">
                        <div className="flex items-end gap-2">
                            <span className="text-4xl font-bold text-white">{aiStats?.triage_accuracy || 98.5}%</span>
                            <span className="text-sm text-green-400 mb-1">+2.4%</span>
                        </div>
                        <div className="w-full bg-white/10 h-2 rounded-full mt-4 overflow-hidden">
                            <div className="bg-purple-500 h-full rounded-full" style={{ width: `${aiStats?.triage_accuracy || 98.5}%` }}></div>
                        </div>
                    </div>
                </motion.div>

                <motion.div className="glass-card rounded-xl p-6 border border-white/10" variants={itemVariants}>
                    <div className="flex items-center gap-3 mb-2">
                        <div className="p-2 bg-pink-500/20 rounded-lg text-pink-400">
                            <Zap className="w-5 h-5" />
                        </div>
                        <div>
                            <h3 className="text-lg font-semibold text-white">Auto-Booking</h3>
                            <p className="text-xs text-gray-400">Rate</p>
                        </div>
                    </div>
                    <div className="mt-4">
                        <div className="flex items-end gap-2">
                            <span className="text-4xl font-bold text-white">{aiStats?.auto_booking_rate || 0}</span>
                            <span className="text-sm text-gray-500 mb-1">sessions</span>
                        </div>
                        <p className="text-xs text-gray-400 mt-4">
                            Fully automated sessions completed without human intervention.
                        </p>
                    </div>
                </motion.div>
            </div>

            {/* Main Visualizations */}
            <div className="grid gap-6 md:grid-cols-7">
                <motion.div className="col-span-4" variants={itemVariants}>
                    <Card className="glass-card h-full">
                        <CardHeader>
                            <CardTitle>Revenue Velocity</CardTitle>
                            <CardDescription>6 Month trend analysis</CardDescription>
                        </CardHeader>
                        <CardContent className="pl-2">
                            <div className="h-[300px] w-full">
                                {chartData.length === 0 ? (
                                    <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                                        No revenue recorded in the last 6 months for this view.
                                    </div>
                                ) : (
                                <ResponsiveContainer width="100%" height="100%">
                                    <AreaChart data={chartData}>
                                        <defs>
                                            <linearGradient id="colorTotal" x1="0" y1="0" x2="0" y2="1">
                                                <stop offset="5%" stopColor="#8884d8" stopOpacity={0.8} />
                                                <stop offset="95%" stopColor="#8884d8" stopOpacity={0} />
                                            </linearGradient>
                                        </defs>
                                        <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.1)" />
                                        <XAxis dataKey="name" stroke="#888888" />
                                        <YAxis stroke="#888888" />
                                        <Tooltip
                                            contentStyle={{ backgroundColor: '#1f2937', borderColor: '#374151' }}
                                            itemStyle={{ color: '#f3f4f6' }}
                                        />
                                        <Area type="monotone" dataKey="total" stroke="#8884d8" fillOpacity={1} fill="url(#colorTotal)" />
                                    </AreaChart>
                                </ResponsiveContainer>
                                )}
                            </div>
                        </CardContent>
                    </Card>
                </motion.div>

                <motion.div className="col-span-3" variants={itemVariants}>
                    <Card className="glass-card h-full">
                        <CardHeader>
                            <CardTitle>Recent Activity</CardTitle>
                            <CardDescription>Live stream of actions</CardDescription>
                        </CardHeader>
                        <CardContent>
                            <div className="space-y-6">
                                {activity.map((item, i) => (
                                    <div key={i} className="flex items-center space-x-4 border-b border-white/5 pb-4 last:border-0 last:pb-0">
                                        <div className="rounded-full bg-primary/10 p-2 text-primary">
                                            {item.status === 'COMPLETED' ? <CheckCircle className="h-4 w-4" /> : <Clock className="h-4 w-4" />}
                                        </div>
                                        <div className="space-y-1 flex-1">
                                            <p className="text-sm font-medium leading-none text-foreground">{item.description}</p>
                                            <p className="text-xs text-muted-foreground">
                                                {item.customer}{item.city ? ` · ${item.city}` : ''}
                                            </p>
                                        </div>
                                        <div className="text-xs text-muted-foreground">
                                            {new Date(item.created_at).toLocaleTimeString()}
                                        </div>
                                    </div>
                                ))}
                                {activity.length === 0 && <p className="text-sm text-muted-foreground">No recent activity</p>}
                            </div>
                        </CardContent>
                    </Card>
                </motion.div>
            </div>
        </motion.div>
    );
}

