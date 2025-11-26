
import { useEffect, useState } from 'react';
import { getVehicles, addVehicle, updateVehicle, deleteVehicle } from '../lib/vehicles';

interface Vehicle {
  id: number;
  license_plate: string;
  make: string;
  model: string;
  fuel_type: string;
}

export default function VehiclesPage() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [form, setForm] = useState({ license_plate: '', make: '', model: '', fuel_type: '' });
  const [editingId, setEditingId] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetchVehicles();
  }, []);

  const fetchVehicles = async () => {
    setLoading(true);
    try {
      const data = await getVehicles();
      setVehicles(data as Vehicle[]);
    } catch (err) {
      setError('Failed to load vehicles.');
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const { name, value } = e.target;
    setForm(prev => ({ ...prev, [name]: value }));
  };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    try {
      await addVehicle(form);
      setForm({ license_plate: '', make: '', model: '', fuel_type: '' });
      fetchVehicles();
    } catch (err) {
      setError('Failed to add vehicle.');
    }
  };

  const handleEdit = (id: number) => {
    const v = vehicles.find(v => v.id === id);
    if (v) {
      setForm({ license_plate: v.license_plate, make: v.make, model: v.model, fuel_type: v.fuel_type });
      setEditingId(id);
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (editingId) {
      try {
        await updateVehicle(editingId, form);
        setForm({ license_plate: '', make: '', model: '', fuel_type: '' });
        setEditingId(null);
        fetchVehicles();
      } catch (err) {
        setError('Failed to update vehicle.');
      }
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Are you sure you want to delete this vehicle?')) return;
    setError('');
    try {
      await deleteVehicle(id);
      fetchVehicles();
    } catch (err) {
      setError('Failed to delete vehicle.');
    }
  };

  return (
    <div className="max-w-4xl mx-auto p-6">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
        {/* Form Section */}
        <div>
          <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6">
            <h2 className="text-xl font-bold mb-6 text-gray-900">{editingId ? 'Edit Vehicle' : 'Add New Vehicle'}</h2>

            {error && (
              <div className="mb-4 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg text-sm">
                {error}
              </div>
            )}

            <form onSubmit={editingId ? handleUpdate : handleAdd} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">License Plate</label>
                <input
                  name="license_plate"
                  placeholder="e.g. MH-12-AB-1234"
                  value={form.license_plate}
                  onChange={handleChange}
                  className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Make</label>
                  <input
                    name="make"
                    placeholder="e.g. Toyota"
                    value={form.make}
                    onChange={handleChange}
                    className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Model</label>
                  <input
                    name="model"
                    placeholder="e.g. Camry"
                    value={form.model}
                    onChange={handleChange}
                    className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Fuel Type</label>
                <input
                  name="fuel_type"
                  placeholder="e.g. Petrol, Diesel, EV"
                  value={form.fuel_type}
                  onChange={handleChange}
                  className="w-full p-3 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition"
                  required
                />
              </div>

              <div className="flex gap-3 pt-2">
                <button
                  type="submit"
                  className="flex-1 bg-blue-600 hover:bg-blue-700 text-white font-semibold py-3 rounded-lg transition"
                >
                  {editingId ? 'Update Vehicle' : 'Add Vehicle'}
                </button>
                {editingId && (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(null);
                      setForm({ license_plate: '', make: '', model: '', fuel_type: '' });
                    }}
                    className="px-6 bg-gray-100 hover:bg-gray-200 text-gray-700 font-semibold py-3 rounded-lg transition"
                  >
                    Cancel
                  </button>
                )}
              </div>
            </form>
          </div>
        </div>

        {/* List Section */}
        <div>
          <h2 className="text-xl font-bold mb-4 text-gray-900">Your Vehicles</h2>
          {loading ? (
            <div className="text-center py-12 text-gray-500">Loading vehicles...</div>
          ) : vehicles.length === 0 ? (
            <div className="bg-gray-50 rounded-xl p-8 text-center border border-dashed border-gray-300">
              <span className="text-4xl mb-3 block">🚘</span>
              <p className="text-gray-600 font-medium">No vehicles added yet</p>
              <p className="text-sm text-gray-500">Add your first vehicle to get started</p>
            </div>
          ) : (
            <div className="space-y-4">
              {vehicles.map(v => (
                <div key={v.id} className="bg-white p-5 rounded-xl shadow-sm border border-gray-100 hover:shadow-md transition">
                  <div className="flex justify-between items-start">
                    <div>
                      <h3 className="font-bold text-lg text-gray-900">{v.make} {v.model}</h3>
                      <p className="text-sm font-mono bg-gray-100 inline-block px-2 py-1 rounded mt-1 text-gray-700">
                        {v.license_plate}
                      </p>
                      <p className="text-xs text-gray-500 mt-2 flex items-center gap-1">
                        <span>⛽</span> {v.fuel_type}
                      </p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleEdit(v.id)}
                        className="p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition"
                        title="Edit"
                      >
                        ✏️
                      </button>
                      <button
                        onClick={() => handleDelete(v.id)}
                        className="p-2 text-red-600 hover:bg-red-50 rounded-lg transition"
                        title="Delete"
                      >
                        🗑️
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
