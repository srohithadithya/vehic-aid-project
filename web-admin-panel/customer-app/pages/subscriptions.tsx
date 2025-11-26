
import { useEffect, useState } from 'react';
import { getSubscriptions, getCurrentSubscription, cancelSubscription, renewSubscription } from '../lib/subscriptions';

interface Subscription {
  id: number;
  plan: string;
  start_date: string;
  end_date: string;
  status: string;
}

export default function SubscriptionsPage() {
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [current, setCurrent] = useState<Subscription | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionMsg, setActionMsg] = useState('');

  useEffect(() => {
    fetchSubscriptions();
    fetchCurrent();
  }, []);

  const fetchSubscriptions = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await getSubscriptions();
      setSubscriptions(data as Subscription[]);
    } catch {
      setError('Failed to load subscriptions.');
    } finally {
      setLoading(false);
    }
  };

  const fetchCurrent = async () => {
    try {
      const data = await getCurrentSubscription();
      setCurrent(data as Subscription);
    } catch {
      setCurrent(null);
    }
  };

  const handleCancel = async (id: number) => {
    if (!window.confirm('Are you sure you want to cancel your subscription?')) return;
    setActionMsg('');
    try {
      await cancelSubscription(id);
      setActionMsg('Subscription cancelled successfully.');
      fetchSubscriptions();
      fetchCurrent();
    } catch {
      setActionMsg('Failed to cancel subscription.');
    }
  };

  const handleRenew = async (id: number) => {
    setActionMsg('');
    try {
      await renewSubscription(id);
      setActionMsg('Subscription renewed successfully.');
      fetchSubscriptions();
      fetchCurrent();
    } catch {
      setActionMsg('Failed to renew subscription.');
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-6">
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-8">
        <h2 className="text-2xl font-bold mb-6 text-gray-900">Your Subscriptions</h2>

        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}

        {actionMsg && (
          <div className="mb-6 bg-blue-50 border border-blue-200 text-blue-700 px-4 py-3 rounded-lg text-sm">
            {actionMsg}
          </div>
        )}

        {current && (
          <div className="mb-8 p-6 bg-gradient-to-r from-blue-50 to-indigo-50 rounded-xl border border-blue-100">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="text-lg font-bold text-gray-900 mb-1">Current Plan: {current.plan}</h3>
                <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${current.status === 'ACTIVE' ? 'bg-green-100 text-green-800' : 'bg-gray-100 text-gray-800'
                  }`}>
                  {current.status}
                </span>
                <p className="text-sm text-gray-600 mt-3">
                  Valid from <b>{new Date(current.start_date).toLocaleDateString()}</b> to <b>{new Date(current.end_date).toLocaleDateString()}</b>
                </p>
              </div>
              <div>
                {current.status === 'ACTIVE' && (
                  <button
                    onClick={() => handleCancel(current.id)}
                    className="bg-white text-red-600 border border-red-200 hover:bg-red-50 px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm"
                  >
                    Cancel Plan
                  </button>
                )}
                {current.status === 'EXPIRED' && (
                  <button
                    onClick={() => handleRenew(current.id)}
                    className="bg-blue-600 text-white hover:bg-blue-700 px-4 py-2 rounded-lg text-sm font-medium transition shadow-sm"
                  >
                    Renew Plan
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        <h3 className="text-lg font-bold text-gray-900 mb-4">Subscription History</h3>
        {loading ? (
          <div className="text-center py-8 text-gray-500">Loading history...</div>
        ) : subscriptions.length === 0 ? (
          <p className="text-gray-500 italic">No subscription history found.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-gray-50 text-gray-500 uppercase font-medium">
                <tr>
                  <th className="px-4 py-3 rounded-tl-lg">Plan</th>
                  <th className="px-4 py-3">Start Date</th>
                  <th className="px-4 py-3">End Date</th>
                  <th className="px-4 py-3 rounded-tr-lg">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {subscriptions.map(s => (
                  <tr key={s.id} className="hover:bg-gray-50 transition">
                    <td className="px-4 py-3 font-medium text-gray-900">{s.plan}</td>
                    <td className="px-4 py-3 text-gray-500">{new Date(s.start_date).toLocaleDateString()}</td>
                    <td className="px-4 py-3 text-gray-500">{new Date(s.end_date).toLocaleDateString()}</td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-1 rounded-full text-xs font-semibold ${s.status === 'ACTIVE' ? 'bg-green-100 text-green-800' :
                          s.status === 'EXPIRED' ? 'bg-gray-100 text-gray-800' :
                            'bg-red-100 text-red-800'
                        }`}>
                        {s.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
