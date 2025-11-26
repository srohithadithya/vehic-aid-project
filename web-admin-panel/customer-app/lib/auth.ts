// Simple auth helpers for Vehic-Aid customer app
import api from './api';

export async function login(username: string, password: string) {
  const res = await api.post('/users/token/', { username, password });
  const data = res.data as any;
  if (data.access) {
    localStorage.setItem('access_token', data.access);
    localStorage.setItem('refresh_token', data.refresh);
  }
  return data;
}

export async function logout() {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
}

export async function getProfile() {
  const res = await api.get('/users/profile/');
  return res.data;
}
