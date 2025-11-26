import api from './api';

export async function createServiceRequest(data: {
  vehicle_id: number;
  service_type: string;
  latitude?: number;
  longitude?: number;
  customer_notes?: string;
}) {
  const res = await api.post('/services/request/', data);
  return res.data;
}

export async function getServiceRequestStatus(id: number) {
  const res = await api.get(`/services/request/${id}/`);
  return res.data;
}

export async function getServiceRequests() {
  const res = await api.get('/services/requests/');
  return (res.data as any).results || res.data;
}
