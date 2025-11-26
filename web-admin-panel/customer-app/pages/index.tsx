import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';

export default function Home() {
  const router = useRouter();
  const [isAuthenticated, setIsAuthenticated] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem('access_token');
    setIsAuthenticated(!!token);
  }, []);

  if (!isAuthenticated) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[80vh] text-center">
        <div className="bg-white p-12 rounded-3xl shadow-xl max-w-2xl mx-auto border border-gray-100">
          <div className="mb-8">
            <span className="text-6xl">🚗</span>
          </div>
          <h1 className="text-5xl font-extrabold text-gray-900 mb-6 tracking-tight">
            Vehic-Aid <span className="text-blue-600">Customer</span>
          </h1>
          <p className="text-xl text-gray-600 mb-10 leading-relaxed max-w-lg mx-auto">
            Your reliable roadside companion. Fast, professional assistance whenever you need it.
          </p>
          <div className="flex flex-col sm:flex-row gap-4 justify-center">
            <Link href="/login" className="px-8 py-4 bg-blue-600 text-white rounded-xl font-bold text-lg hover:bg-blue-700 transition shadow-lg hover:shadow-xl transform hover:-translate-y-1">
              Login to Account
            </Link>
            <Link href="/register" className="px-8 py-4 bg-white text-blue-600 border-2 border-blue-600 rounded-xl font-bold text-lg hover:bg-blue-50 transition shadow-md hover:shadow-lg transform hover:-translate-y-1">
              Create Account
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="bg-blue-600 rounded-2xl p-8 text-white shadow-lg">
        <h1 className="text-3xl font-bold mb-2">Welcome back! 👋</h1>
        <p className="text-blue-100 text-lg">What help do you need today?</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Link href="/service-request" className="group">
          <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 hover:shadow-md transition h-full flex flex-col items-center text-center group-hover:border-blue-200">
            <div className="w-16 h-16 bg-red-100 rounded-full flex items-center justify-center mb-6 group-hover:bg-red-200 transition">
              <span className="text-3xl">🆘</span>
            </div>
            <h2 className="text-xl font-bold text-gray-900 mb-2">Request Assistance</h2>
            <p className="text-gray-500">Get immediate help for towing, flat tires, or battery issues.</p>
          </div>
        </Link>

        <Link href="/vehicles" className="group">
          <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 hover:shadow-md transition h-full flex flex-col items-center text-center group-hover:border-blue-200">
            <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mb-6 group-hover:bg-green-200 transition">
              <span className="text-3xl">🚘</span>
            </div>
            <h2 className="text-xl font-bold text-gray-900 mb-2">My Vehicles</h2>
            <p className="text-gray-500">Manage your registered vehicles and their details.</p>
          </div>
        </Link>

        <Link href="/bookings" className="group">
          <div className="bg-white p-8 rounded-2xl shadow-sm border border-gray-100 hover:shadow-md transition h-full flex flex-col items-center text-center group-hover:border-blue-200">
            <div className="w-16 h-16 bg-purple-100 rounded-full flex items-center justify-center mb-6 group-hover:bg-purple-200 transition">
              <span className="text-3xl">📅</span>
            </div>
            <h2 className="text-xl font-bold text-gray-900 mb-2">Booking History</h2>
            <p className="text-gray-500">View past services and track active requests.</p>
          </div>
        </Link>
      </div>
    </div>
  );
}
