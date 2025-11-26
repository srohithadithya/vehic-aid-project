"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import apiClient from "@/lib/api";

interface ServiceRequest {
    id: number;
    booker: string;
    service_type: string;
    status: string;
    latitude: number;
    longitude: number;
    customer_notes: string;
    created_at: string;
    priority: string;
}

export default function ProviderDashboard() {
    const router = useRouter();
    const [requests, setRequests] = useState<ServiceRequest[]>([]);
    const [stats, setStats] = useState({
        total_requests: 0,
        completed: 0,
        in_progress: 0,
        earnings: 0,
    });
    const [isAvailable, setIsAvailable] = useState(true);
    const [loading, setLoading] = useState(true);
    const [username, setUsername] = useState("");

    useEffect(() => {
        const token = localStorage.getItem("provider_access_token");
        const storedUsername = localStorage.getItem("provider_username");

        if (!token) {
            router.push("/login");
            return;
        }

        if (storedUsername) {
            setUsername(storedUsername);
        }

        fetchDashboardData();
    }, [router]);

    const fetchDashboardData = async () => {
        try {
            setLoading(true);
            // Fetch service requests assigned to this provider
            const requestsRes = await apiClient.get("/services/admin/bookings/");
            setRequests(requestsRes.data || []);

            // Calculate stats
            const completed = requestsRes.data?.filter((r: ServiceRequest) => r.status === "COMPLETED").length || 0;
            const inProgress = requestsRes.data?.filter((r: ServiceRequest) => r.status === "IN_PROGRESS" || r.status === "DISPATCHED").length || 0;

            setStats({
                total_requests: requestsRes.data?.length || 0,
                completed,
                in_progress: inProgress,
                earnings: completed * 400, // ₹400 per completed request
            });
        } catch (error) {
            console.error("Error fetching dashboard data:", error);
        } finally {
            setLoading(false);
        }
    };

    const handleLogout = () => {
        localStorage.removeItem("provider_access_token");
        localStorage.removeItem("provider_refresh_token");
        localStorage.removeItem("provider_username");
        router.push("/login");
    };

    const toggleAvailability = async () => {
        setIsAvailable(!isAvailable);
        // In a real app, this would call an API to update provider availability
    };

    const acceptRequest = async (requestId: number) => {
        try {
            await apiClient.put(`/services/provider/update/${requestId}/`, {
                status: "DISPATCHED",
            });
            fetchDashboardData();
        } catch (error) {
            console.error("Error accepting request:", error);
        }
    };

    const completeRequest = async (requestId: number) => {
        try {
            await apiClient.put(`/services/provider/update/${requestId}/`, {
                status: "COMPLETED",
            });
            fetchDashboardData();
        } catch (error) {
            console.error("Error completing request:", error);
        }
    };

    const getStatusColor = (status: string) => {
        switch (status) {
            case "COMPLETED":
                return "bg-green-100 text-green-800";
            case "IN_PROGRESS":
            case "DISPATCHED":
                return "bg-blue-100 text-blue-800";
            case "PENDING_DISPATCH":
                return "bg-yellow-100 text-yellow-800";
            case "CANCELLED":
                return "bg-red-100 text-red-800";
            default:
                return "bg-gray-100 text-gray-800";
        }
    };

    const getPriorityColor = (priority: string) => {
        switch (priority) {
            case "URGENT":
                return "text-red-600 font-bold";
            case "HIGH":
                return "text-orange-600 font-semibold";
            case "MEDIUM":
                return "text-yellow-600";
            default:
                return "text-gray-600";
        }
    };

    if (loading) {
        return (
            <div className="flex items-center justify-center min-h-screen">
                <div className="text-center">
                    <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600 mx-auto mb-4"></div>
                    <p className="text-gray-600">Loading dashboard...</p>
                </div>
            </div>
        );
    }

    return (
        <div className="min-h-screen bg-gray-50">
            {/* Header */}
            <header className="bg-white shadow-sm border-b">
                <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
                    <div className="flex justify-between items-center">
                        <div>
                            <h1 className="text-2xl font-bold text-gray-900">🚗 Vehic-Aid Provider</h1>
                            <p className="text-sm text-gray-600">Welcome, {username}!</p>
                        </div>
                        <div className="flex items-center gap-4">
                            <div className="flex items-center gap-2">
                                <span className="text-sm font-medium text-gray-700">Status:</span>
                                <button
                                    onClick={toggleAvailability}
                                    className={`px-4 py-2 rounded-full text-sm font-semibold transition ${isAvailable
                                        ? "bg-green-100 text-green-800 hover:bg-green-200"
                                        : "bg-gray-100 text-gray-800 hover:bg-gray-200"
                                        }`}
                                >
                                    {isAvailable ? "🟢 Available" : "🔴 Offline"}
                                </button>
                            </div>
                            <button
                                onClick={handleLogout}
                                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition"
                            >
                                Logout
                            </button>
                        </div>
                    </div>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
                {/* Stats Grid */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-8">
                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <div className="flex items-center justify-between">
                            <div>
                                <p className="text-sm font-medium text-gray-600">Total Requests</p>
                                <p className="text-3xl font-bold text-gray-900 mt-2">{stats.total_requests}</p>
                            </div>
                            <div className="bg-blue-100 p-3 rounded-full">
                                <svg className="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2" />
                                </svg>
                            </div>
                        </div>
                    </div>

                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <div className="flex items-center justify-between">
                            <div>
                                <p className="text-sm font-medium text-gray-600">In Progress</p>
                                <p className="text-3xl font-bold text-blue-600 mt-2">{stats.in_progress}</p>
                            </div>
                            <div className="bg-blue-100 p-3 rounded-full">
                                <svg className="w-6 h-6 text-blue-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 10V3L4 14h7v7l9-11h-7z" />
                                </svg>
                            </div>
                        </div>
                    </div>

                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <div className="flex items-center justify-between">
                            <div>
                                <p className="text-sm font-medium text-gray-600">Completed</p>
                                <p className="text-3xl font-bold text-green-600 mt-2">{stats.completed}</p>
                            </div>
                            <div className="bg-green-100 p-3 rounded-full">
                                <svg className="w-6 h-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                            </div>
                        </div>
                    </div>

                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <div className="flex items-center justify-between">
                            <div>
                                <p className="text-sm font-medium text-gray-600">Earnings</p>
                                <p className="text-3xl font-bold text-green-600 mt-2">₹{stats.earnings}</p>
                            </div>
                            <div className="bg-green-100 p-3 rounded-full">
                                <svg className="w-6 h-6 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                                </svg>
                            </div>
                        </div>
                    </div>
                </div>

                {/* Service Requests */}
                <div className="bg-white rounded-xl shadow-sm border">
                    <div className="px-6 py-4 border-b">
                        <h2 className="text-xl font-bold text-gray-900">Service Requests</h2>
                        <p className="text-sm text-gray-600 mt-1">Manage your assigned service requests</p>
                    </div>

                    <div className="divide-y">
                        {requests.length === 0 ? (
                            <div className="px-6 py-12 text-center text-gray-500">
                                <svg className="w-16 h-16 mx-auto mb-4 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20 13V6a2 2 0 00-2-2H6a2 2 0 00-2 2v7m16 0v5a2 2 0 01-2 2H6a2 2 0 01-2-2v-5m16 0h-2.586a1 1 0 00-.707.293l-2.414 2.414a1 1 0 01-.707.293h-3.172a1 1 0 01-.707-.293l-2.414-2.414A1 1 0 006.586 13H4" />
                                </svg>
                                <p className="text-lg font-medium">No service requests yet</p>
                                <p className="text-sm mt-1">New requests will appear here</p>
                            </div>
                        ) : (
                            requests.map((request) => (
                                <div key={request.id} className="px-6 py-4 hover:bg-gray-50 transition">
                                    <div className="flex items-start justify-between">
                                        <div className="flex-1">
                                            <div className="flex items-center gap-3 mb-2">
                                                <h3 className="text-lg font-semibold text-gray-900">
                                                    {request.service_type.replace(/_/g, " ")}
                                                </h3>
                                                <span className={`px-3 py-1 rounded-full text-xs font-medium ${getStatusColor(request.status)}`}>
                                                    {request.status.replace(/_/g, " ")}
                                                </span>
                                                <span className={`text-xs ${getPriorityColor(request.priority)}`}>
                                                    {request.priority} Priority
                                                </span>
                                            </div>

                                            <div className="space-y-1 text-sm text-gray-600">
                                                <p><span className="font-medium">Customer:</span> {request.booker}</p>
                                                <p><span className="font-medium">Location:</span> {request.latitude.toFixed(4)}, {request.longitude.toFixed(4)}</p>
                                                {request.customer_notes && (
                                                    <p><span className="font-medium">Notes:</span> {request.customer_notes}</p>
                                                )}
                                                <p><span className="font-medium">Requested:</span> {new Date(request.created_at).toLocaleString()}</p>
                                            </div>
                                        </div>

                                        <div className="flex gap-2 ml-4">
                                            {request.status === "PENDING_DISPATCH" && (
                                                <button
                                                    onClick={() => acceptRequest(request.id)}
                                                    className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition text-sm font-medium"
                                                >
                                                    Accept
                                                </button>
                                            )}
                                            {(request.status === "DISPATCHED" || request.status === "IN_PROGRESS") && (
                                                <button
                                                    onClick={() => completeRequest(request.id)}
                                                    className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition text-sm font-medium"
                                                >
                                                    Complete
                                                </button>
                                            )}
                                            <a
                                                href={`https://www.google.com/maps/search/?api=1&query=${request.latitude},${request.longitude}`}
                                                target="_blank"
                                                rel="noopener noreferrer"
                                                className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg hover:bg-gray-50 transition text-sm font-medium"
                                            >
                                                View Map
                                            </a>
                                        </div>
                                    </div>
                                </div>
                            ))
                        )}
                    </div>
                </div>

                {/* Quick Actions */}
                <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <h3 className="font-semibold text-gray-900 mb-2">📍 Update Location</h3>
                        <p className="text-sm text-gray-600 mb-4">Share your current location with customers</p>
                        <button className="w-full px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition text-sm font-medium">
                            Update Location
                        </button>
                    </div>

                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <h3 className="font-semibold text-gray-900 mb-2">💰 View Earnings</h3>
                        <p className="text-sm text-gray-600 mb-4">Check your earnings and payout history</p>
                        <button className="w-full px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition text-sm font-medium">
                            View Details
                        </button>
                    </div>

                    <div className="bg-white p-6 rounded-xl shadow-sm border">
                        <h3 className="font-semibold text-gray-900 mb-2">⚙️ Settings</h3>
                        <p className="text-sm text-gray-600 mb-4">Manage your profile and preferences</p>
                        <button className="w-full px-4 py-2 bg-gray-600 text-white rounded-lg hover:bg-gray-700 transition text-sm font-medium">
                            Open Settings
                        </button>
                    </div>
                </div>
            </main>
        </div>
    );
}
