import api from './api';

export async function getBookings() {
  const res = await api.get('/services/requests/');
  return res.data;
}

export async function getBooking(id: number) {
  const res = await api.get(`/services/requests/${id}/`);
  return res.data;
}
