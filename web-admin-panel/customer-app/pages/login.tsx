

import { useState } from 'react';
import { useRouter } from 'next/router';
import { login } from '../lib/auth';

export default function LoginPage() {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const router = useRouter();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!username || !password) {
      setError('Username and password are required.');
      return;
    }
    try {
      await login(username, password);
      router.push('/');
    } catch (err: any) {
      setError(err?.response?.data?.detail || 'Login failed.');
    }
  };

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-br from-blue-50 to-blue-100 font-sans">
      <form
        onSubmit={handleSubmit}
        className="bg-white p-10 rounded-2xl shadow-xl w-full max-w-sm border border-blue-100 animate-fade-in"
      >
        <div className="flex flex-col items-center mb-6">
          <img src="/logo.svg" alt="Vehic-Aid Logo" className="h-12 mb-2" />
          <h2 className="text-3xl font-extrabold text-blue-700 tracking-tight mb-1">Sign In</h2>
          <span className="text-gray-400 text-sm">Welcome back! Please login to continue.</span>
        </div>
        {error && <div className="mb-4 text-red-600 text-center text-sm bg-red-50 rounded p-2 border border-red-100">{error}</div>}
        <input
          type="text"
          placeholder="Username"
          value={username}
          onChange={e => setUsername(e.target.value)}
          className="w-full mb-4 p-3 border border-blue-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-400 transition"
          required
        />
        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          className="w-full mb-6 p-3 border border-blue-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-400 transition"
          required
        />
        <button
          type="submit"
          className="w-full bg-gradient-to-r from-blue-600 to-blue-500 hover:from-blue-700 hover:to-blue-600 text-white py-2 rounded-lg font-semibold shadow-md transition"
        >
          Login
        </button>
        <div className="mt-6 text-center text-sm text-gray-500">
          <a href="/register" className="text-blue-600 hover:underline">Create an account</a> |{' '}
          <a href="/reset-password" className="text-blue-600 hover:underline">Forgot password?</a>
        </div>
      </form>
    </main>
  );
}
