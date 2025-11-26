import { useRouter } from 'next/router';
import { useEffect, useState } from 'react';
import { getBooking } from '../../lib/bookings';
import { ServiceWebSocket } from '../../lib/websocket';
import api from '../../lib/api';

interface Booking {
  id: number;
  vehicle: string;
  service_type: string;
  created_at: string;
  status: string;
  description: string;
}

export default function BookingDetailPage() {
  const router = useRouter();
  const { id } = router.query;
  const [booking, setBooking] = useState<Booking | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (id) {
      fetchBooking();

      // Connect to WebSocket
      const ws = new ServiceWebSocket(Number(id), (data) => {
        console.log('Received update:', data);
        if (data.status) {
          setBooking(prev => prev ? { ...prev, status: data.status } : null);
        }
      });
      ws.connect();

      return () => ws.disconnect();
    }
    // eslint-disable-next-line
  }, [id]);

  const fetchBooking = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getBooking(Number(id));
      setBooking(data as Booking);
    } catch {
      setError('Failed to load booking.');
    } finally {
      setLoading(false);
    }
  };

  const loadRazorpay = () => {
    return new Promise((resolve) => {
      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.onload = () => resolve(true);
      script.onerror = () => resolve(false);
      document.body.appendChild(script);
    });
  };

  const handlePayment = async () => {
    if (!booking) return;

    const res = await loadRazorpay();
    if (!res) {
      alert('Razorpay SDK failed to load. Are you online?');
      return;
    }

    try {
      const { data: order } = await api.post<{
        amount: number;
        currency: string;
        id: string;
      }>('/payments/create-order/', {
        amount: 500, // Fixed booking fee for now
        service_request_id: booking.id,
        currency: 'INR'
      });

      const options = {
        key: process.env.NEXT_PUBLIC_RAZORPAY_KEY_ID,
        amount: order.amount,
        currency: order.currency,
        name: 'Vehic-Aid',
        description: `Payment for ${booking.service_type}`,
        order_id: order.id,
        handler: async function (response: any) {
          alert('Payment Successful! Payment ID: ' + response.razorpay_payment_id);
          // Ideally verify payment here
        },
        prefill: {
          name: 'Vehic-Aid Customer', // Could fetch from user profile
          email: 'customer@example.com',
          contact: '9999999999'
        },
        theme: {
          color: '#2563EB'
        }
      };

      const paymentObject = new (window as any).Razorpay(options);
      paymentObject.open();
    } catch (err) {
      console.error(err);
      alert('Payment initiation failed. Please try again.');
    }
  };

  if (loading) return <div className="p-8 text-center text-gray-500">Loading booking details...</div>;
  if (error) return <div className="p-8 text-center text-red-600">{error}</div>;
  if (!booking) return <div className="p-8 text-center text-gray-500">No booking found.</div>;

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'COMPLETED': return 'bg-green-100 text-green-800';
      case 'IN_PROGRESS': return 'bg-blue-100 text-blue-800';
      case 'PENDING': return 'bg-yellow-100 text-yellow-800';
      case 'CANCELLED': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-6">
      <button
        onClick={() => router.back()}
        className="mb-6 text-gray-500 hover:text-gray-900 flex items-center gap-2 transition"
      >
        ← Back to Bookings
      </button>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        <div className="p-8 border-b border-gray-100">
          <div className="flex justify-between items-start mb-4">
            <div>
              <h1 className="text-2xl font-bold text-gray-900 mb-2">Booking #{booking.id}</h1>
              <p className="text-gray-500 text-sm">Created on {new Date(booking.created_at).toLocaleString()}</p>
            </div>
            <span className={`px-4 py-2 rounded-full text-sm font-semibold ${getStatusColor(booking.status)}`}>
              {booking.status}
            </span>
          </div>
        </div>

        <div className="p-8 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wider mb-2">Service Details</h3>
              <p className="text-lg font-semibold text-gray-900">{booking.service_type}</p>
              <p className="text-gray-600 mt-1">{booking.description || 'No additional notes provided.'}</p>
            </div>
            <div>
              <h3 className="text-sm font-medium text-gray-500 uppercase tracking-wider mb-2">Vehicle</h3>
              <p className="text-lg font-semibold text-gray-900">{booking.vehicle}</p>
            </div>
          </div>

          {booking.status === 'COMPLETED' && (
            <div className="bg-blue-50 rounded-xl p-6 border border-blue-100 flex justify-between items-center">
              <div>
                <h3 className="text-lg font-bold text-gray-900">Payment Due</h3>
                <p className="text-sm text-gray-600">Total Amount: ₹500.00</p>
              </div>
              <button
                onClick={handlePayment}
                className="bg-blue-600 hover:bg-blue-700 text-white font-bold py-2 px-6 rounded-lg transition shadow-md"
              >
                Pay Now
              </button>
            </div>
          )}

          <div className="bg-gray-50 rounded-xl p-6 border border-gray-100">
            <h3 className="text-sm font-medium text-gray-900 mb-2">Need help?</h3>
            <p className="text-sm text-gray-600">
              If you need to cancel or modify this request, please contact our support team immediately.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
