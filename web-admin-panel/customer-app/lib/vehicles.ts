import api from './api';

export async function getVehicles() {
  const res = await api.get('/services/vehicles/');
  return (res.data as any).results || res.data;
}

export async function addVehicle(data: { license_plate: string; make: string; model: string; fuel_type: string }) {
  const res = await api.post('/services/vehicles/', data);
  return res.data;
}

export async function updateVehicle(id: number, data: any) {
  const res = await api.put(`/services/vehicles/${id}/`, data);
  return res.data;
}

export async function deleteVehicle(id: number) {
  const res = await api.delete(`/services/vehicles/${id}/`);
  return res.data;
}
