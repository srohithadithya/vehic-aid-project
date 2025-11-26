import { useEffect, useState } from 'react';
import { useRouter } from 'next/router';
import { getVehicles } from '../lib/vehicles';
import { createServiceRequest } from '../lib/serviceRequests';

interface Vehicle {
  id: number;
  license_plate: string;
  make: string;
  model: string;
  fuel_type: string;
}

const SERVICE_TYPES = [
  { value: 'TOWING', label: 'Towing Service' },
  { value: 'FLAT_TIRE', label: 'Flat Tire' },
  { value: 'BATTERY', label: 'Battery Jumpstart' },
  { value: 'FUEL', label: 'Fuel Delivery' },
  { value: 'LOCKOUT', label: 'Lockout Service' },
  { value: 'MECHANICAL', label: 'Mechanical Issue' },
];

export default function ServiceRequestPage() {
  const router = useRouter();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [form, setForm] = useState({
    vehicle_id: '',
    service_type: '',
    customer_notes: '',
    latitude: '',
    longitude: ''
  });
  const [success, setSuccess] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);

  useEffect(() => {
    fetchVehicles();
  }, []);

  const fetchVehicles = async () => {
    try {
      const data = await getVehicles();
      setVehicles(data as Vehicle[]);
    } catch (err) {
      console.error("Error fetching vehicles:", err);
      setError('Failed to load vehicles. Please add a vehicle first.');
    }
  };

  const getLocation = () => {
    setLocating(true);
    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser');
      setLocating(false);
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        setForm(prev => ({
          ...prev,
          latitude: position.coords.latitude.toString(),
          longitude: position.coords.longitude.toString()
        }));
        setLocating(false);
      },
      () => {
        setError('Unable to retrieve your location');
        setLocating(false);
      }
    );
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setForm(prev => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess(false);
    setLoading(true);

    if (!form.vehicle_id || !form.service_type) {
      setError('Vehicle and service type are required.');
      setLoading(false);
      return;
    }

    try {
      await createServiceRequest({
        vehicle_id: Number(form.vehicle_id),
        service_type: form.service_type,
        customer_notes: form.customer_notes,
        latitude: form.latitude ? Number(form.latitude) : undefined,
        longitude: form.longitude ? Number(form.longitude) : undefined,
      });
      setSuccess(true);
      setTimeout(() => router.push('/bookings'), 2000);
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Failed to submit request.');
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto p-6">
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-8">
        <h2 className="text-2xl font-bold mb-6 text-gray-900">Request Assistance</h2>

        {error && (
          <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
            {error}
          </div>
        )}

        {success && (
          <div className="mb-6 bg-green-50 border border-green-200 text-green-700 px-4 py-3 rounded-lg text-sm">
            Request submitted successfully! Redirecting...
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Select Vehicle</label>
            <select
              name="vehicle_id"
              value={form.vehicle_id}
              onChange={handleChange}
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
              required
            >
              <option value="">-- Choose a vehicle --</option>
              {vehicles.map(v => (
                <option key={v.id} value={v.id}>
                  {v.license_plate} - {v.make} {v.model}
                </option>
              ))}
            </select>
            {vehicles.length === 0 && (
              <p className="mt-2 text-sm text-gray-500">
                No vehicles found. <a href="/vehicles" className="text-blue-600 hover:underline">Add a vehicle</a> first.
              </p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Service Type</label>
            <select
              name="service_type"
              value={form.service_type}
              onChange={handleChange}
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
              required
            >
              <option value="">-- What's the issue? --</option>
              {SERVICE_TYPES.map(type => (
                <option key={type.value} value={type.value}>
                  {type.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Location</label>
            <div className="grid grid-cols-2 gap-4 mb-3">
              <input
                name="latitude"
                placeholder="Latitude"
                value={form.latitude}
                onChange={handleChange}
                className="p-3 border border-gray-300 rounded-lg bg-gray-50"
                readOnly
              />
              <input
                name="longitude"
                placeholder="Longitude"
                value={form.longitude}
                onChange={handleChange}
                className="p-3 border border-gray-300 rounded-lg bg-gray-50"
                readOnly
              />
            </div>
            <button
              type="button"
              onClick={getLocation}
              disabled={locating}
              className="text-sm flex items-center text-blue-600 hover:text-blue-700 font-medium"
            >
              {locating ? (
                <span>📍 Getting location...</span>
              ) : (
                <span>📍 Get Current Location</span>
              )}
            </button>
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">Additional Notes</label>
            <textarea
              name="customer_notes"
              placeholder="Describe the problem in more detail..."
              value={form.customer_notes}
              onChange={handleChange}
              rows={4}
              className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
            />
          </div>

          <button
            type="submit"
            className="w-full bg-blue-600 hover:bg-blue-700 text-white font-bold py-4 rounded-xl transition shadow-md hover:shadow-lg disabled:opacity-50 disabled:cursor-not-allowed"
            disabled={loading}
          >
            {loading ? 'Submitting Request...' : 'Submit Request'}
          </button>
        </form>
      </div>
    </div>
  );
}
