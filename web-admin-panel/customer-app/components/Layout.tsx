import Link from 'next/link';
import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import { logout } from '../lib/auth';

export default function Layout({ children }: { children: React.ReactNode }) {
    const router = useRouter();
    const [isAuthenticated, setIsAuthenticated] = useState(false);

    useEffect(() => {
        const token = localStorage.getItem('access_token');
        setIsAuthenticated(!!token);
    }, [router.pathname]);

    const handleLogout = async () => {
        await logout();
        setIsAuthenticated(false);
        router.push('/login');
    };

    if (router.pathname === '/login' || router.pathname === '/register') {
        return <>{children}</>;
    }

    return (
        <div className="min-h-screen bg-gray-50">
            <nav className="bg-white shadow-sm border-b">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                    <div className="flex justify-between h-16">
                        <div className="flex">
                            <Link href="/" className="flex-shrink-0 flex items-center font-bold text-xl text-blue-600">
                                🚗 Vehic-Aid
                            </Link>
                            {isAuthenticated && (
                                <div className="hidden sm:ml-6 sm:flex sm:space-x-8">
                                    <Link href="/" className={`${router.pathname === '/' ? 'border-blue-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}>
                                        Dashboard
                                    </Link>
                                    <Link href="/service-request" className={`${router.pathname === '/service-request' ? 'border-blue-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}>
                                        Book Service
                                    </Link>
                                    <Link href="/vehicles" className={`${router.pathname === '/vehicles' ? 'border-blue-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}>
                                        My Vehicles
                                    </Link>
                                    <Link href="/bookings" className={`${router.pathname === '/bookings' ? 'border-blue-500 text-gray-900' : 'border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-700'} inline-flex items-center px-1 pt-1 border-b-2 text-sm font-medium`}>
                                        History
                                    </Link>
                                </div>
                            )}
                        </div>
                        <div className="flex items-center">
                            {isAuthenticated ? (
                                <button
                                    onClick={handleLogout}
                                    className="ml-4 px-4 py-2 text-sm font-medium text-red-600 bg-red-50 rounded-md hover:bg-red-100 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-red-500"
                                >
                                    Logout
                                </button>
                            ) : (
                                <div className="space-x-4">
                                    <Link href="/login" className="text-gray-500 hover:text-gray-900 font-medium">Login</Link>
                                    <Link href="/register" className="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700 font-medium">Register</Link>
                                </div>
                            )}
                        </div>
                    </div>
                </div>
            </nav>
            <main className="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
                {children}
            </main>
        </div>
    );
}
