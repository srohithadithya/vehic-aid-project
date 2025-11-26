import api from './api';

export async function getSubscriptions() {
  const res = await api.get('/services/subscriptions/');
  return res.data;
}

export async function getCurrentSubscription() {
  const res = await api.get('/services/subscriptions/current/');
  return res.data;
}

export async function createSubscription(data: { plan: number; auto_renew: boolean }) {
  const res = await api.post('/services/subscriptions/', data);
  return res.data;
}

export async function cancelSubscription(id: number) {
  const res = await api.post(`/services/subscriptions/${id}/cancel/`);
  return res.data;
}

export async function renewSubscription(id: number) {
  const res = await api.post(`/services/subscriptions/${id}/renew/`);
  return res.data;
}
