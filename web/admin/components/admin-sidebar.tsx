'use client';

import Link from 'next/link';
import Image from 'next/image';
import { usePathname } from 'next/navigation';
import { LayoutDashboard, Users, Wrench, IndianRupee, Settings, LogOut, TrendingUp, Activity, Bot, ShieldCheck, UserCog, MapPin } from 'lucide-react';
import { useAdminMe } from '@/lib/admin-scope';
import { Button } from '@/components/ui/button';

import { useLanguage } from '@/context/LanguageContext';

export function AdminSidebar() {
    const pathname = usePathname();
    const { t } = useLanguage();
    const me = useAdminMe();
    const regional = Boolean(me?.is_regional_admin);

    const sidebarItems = [
        { icon: LayoutDashboard, label: t('nav.dashboard'), href: '/dashboard' },
        { icon: Users, label: t('nav.users'), href: '/users' },
        { icon: ShieldCheck, label: t('nav.providers'), href: '/providers' },
        { icon: Wrench, label: t('nav.bookings'), href: '/bookings' },
        { icon: IndianRupee, label: t('nav.payments'), href: '/payments' },
        // National-only reports are hidden from regional admins (the API refuses them too).
        ...(regional ? [] : [
            { icon: Activity, label: t('nav.iot'), href: '/iot-fleet' },
            { icon: Bot, label: t('nav.ai'), href: '/ai-monitor' },
            { icon: TrendingUp, label: t('nav.analytics'), href: '/analytics' },
        ]),
        ...(me?.is_superuser ? [{ icon: UserCog, label: t('nav.team'), href: '/team' }] : []),
    ];

    return (
        <div className="pb-12 w-64 min-h-screen hidden md:block relative">
            {/* Sidebar Background */}
            <div className="fixed inset-y-0 w-64 bg-slate-900 border-r border-slate-800 z-10 transition-all duration-300">
                <div className="space-y-4 py-6">
                    <div className="px-3 py-2">
                        <div className="flex items-center gap-3 mb-6 px-6">
                            <div className="relative h-10 w-10">
                                <Image
                                    src="/logo.png"
                                    alt="Vehic-Aid Logo"
                                    fill
                                    className="object-contain"
                                />
                            </div>
                            <h2 className="text-xl font-bold tracking-tight text-white">
                                Vehic-Aid
                            </h2>
                        </div>
                        <div className="space-y-1">
                            {sidebarItems.map((item) => (
                                <Button
                                    key={item.href}
                                    variant="ghost"
                                    className={`w-full justify-start transition-all duration-200 ${pathname.startsWith(item.href)
                                        ? 'bg-primary text-primary-foreground hover:bg-primary/90 shadow-md'
                                        : 'text-slate-400 hover:text-white hover:bg-slate-800'
                                        }`}
                                    asChild
                                >
                                    <Link href={item.href}>
                                        <item.icon className="mr-3 h-5 w-5" />
                                        {item.label}
                                    </Link>
                                </Button>
                            ))}
                        </div>
                    </div>
                    {regional && (
                        <div className="mx-6 mt-2 rounded-lg border border-amber-500/20 bg-amber-500/10 px-3 py-2 text-xs text-amber-300">
                            <p className="flex items-center gap-1 font-medium"><MapPin className="h-3 w-3" /> Regional admin</p>
                            <p className="mt-0.5 text-amber-200/80">
                                {[me?.managed_city, me?.managed_state].filter(Boolean).join(', ')}
                            </p>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
}
