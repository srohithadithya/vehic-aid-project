import { useState } from 'react';

export default function ResetPasswordPage() {
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!email) {
      setError('Email is required.');
      return;
    }
    // TODO: Connect to backend API
    setSent(true);
  };

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-8">
      <form onSubmit={handleSubmit} className="bg-white p-8 rounded shadow-md w-full max-w-sm">
        <h2 className="text-2xl font-bold mb-6 text-center">Reset Password</h2>
        {error && <div className="mb-4 text-red-600 text-center text-sm">{error}</div>}
        {sent ? (
          <div className="mb-4 text-green-600 text-center text-sm">Password reset link sent!</div>
        ) : (
          <>
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              className="w-full mb-6 p-2 border rounded"
              required
            />
            <button type="submit" className="w-full bg-blue-600 text-white py-2 rounded font-semibold">Send Reset Link</button>
          </>
        )}
        <div className="mt-4 text-center text-sm">
          <a href="/login" className="text-blue-600 hover:underline">Back to login</a>
        </div>
      </form>
    </main>
  );
}
