import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock } from 'lucide-react';
import { useAuth } from '../../stores/authStore';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState(import.meta.env.PROD ? '' : 'admin@mysurusmartbus.in');
  const [password, setPassword] = useState(import.meta.env.PROD ? '' : 'Admin@123');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await login(email, password);
      if (user.role === 'admin' || user.role === 'operator') {
        navigate('/admin');
      } else {
        navigate('/');
      }
    } catch (err: any) {
      setError(err.message || 'Login failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 py-16 sm:py-20">
      <div className="bg-white rounded-2xl border border-slate-200/90 p-7 sm:p-8 shadow-md space-y-6">
        <div className="text-center space-y-2.5">
          <div className="w-12 h-12 rounded-2xl bg-navy-900 text-teal-400 flex items-center justify-center mx-auto shadow-sm">
            <Lock className="w-5 h-5" />
          </div>
          <h1 className="font-display text-2xl font-bold text-navy-900">
            Administrator Sign In
          </h1>
          <p className="text-xs text-slate-500">
            Protected administrator access for Mysuru Smart Urban Bus operations. Public monitoring requires no login.
          </p>
        </div>

        {error && (
          <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1.5">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1.5">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3.5 py-2.5 text-sm border border-slate-200 rounded-xl focus:outline-none focus:ring-2 focus:ring-teal-500"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 rounded-xl bg-teal-600 hover:bg-teal-700 text-white font-bold text-sm shadow-sm disabled:opacity-60 transition-colors"
          >
            {submitting ? 'Signing in...' : 'Sign In to Control Center'}
          </button>
        </form>

        {!import.meta.env.PROD && (
          <div className="border-t border-slate-100 pt-5 space-y-2.5">
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
              Pilot Demo Credentials
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <button
                type="button"
                onClick={() => {
                  setEmail('admin@mysurusmartbus.in');
                  setPassword('Admin@123');
                }}
                className="px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 font-semibold text-navy-900 transition-colors"
              >
                Fill Admin
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail('operator@mysurusmartbus.in');
                  setPassword('Operator@123');
                }}
                className="px-3 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 font-semibold text-navy-900 transition-colors"
              >
                Fill Operator
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
