import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Bus, LogOut, Menu, Radio, ShieldCheck, X } from 'lucide-react';
import { useAuth } from '../stores/authStore';

const NAV_ITEMS = [
  { to: '/', label: 'Live Dashboard' },
  { to: '/routes', label: 'Routes & ETA' },
  { to: '/control-centre', label: 'Control Centre' },
  { to: '/demo', label: 'Traffic & Demo' },
  { to: '/overview', label: 'Overview' },
  { to: '/about', label: 'About Pilot' },
];

export const Navbar: React.FC = () => {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-navy-900/95 backdrop-blur-md text-white border-b border-navy-800 shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <Link to="/" className="flex items-center gap-3 shrink-0 group">
          <div className="w-9 h-9 rounded-xl bg-teal-500 group-hover:bg-teal-400 transition-colors flex items-center justify-center text-white shadow-sm">
            <Bus className="w-5 h-5" />
          </div>
          <div className="leading-tight">
            <div className="font-display font-bold text-sm sm:text-base tracking-tight whitespace-nowrap">
              SMART URBAN BUS
            </div>
            <div className="text-[11px] text-teal-400 font-semibold tracking-wider uppercase whitespace-nowrap">
              Mysuru Pilot
            </div>
          </div>
        </Link>

        <nav className="hidden md:flex items-center gap-1.5">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              className={({ isActive }) =>
                `px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap transition-all ${
                  isActive
                    ? 'bg-teal-500/20 text-teal-300 border border-teal-400/30'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white border border-transparent'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
          {user && (user.role === 'admin' || user.role === 'operator') && (
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                `px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap transition-all ${
                  isActive
                    ? 'bg-teal-500/20 text-teal-300 border border-teal-400/30'
                    : 'text-slate-300 hover:bg-navy-800 hover:text-white border border-transparent'
                }`
              }
            >
              Admin
            </NavLink>
          )}
        </nav>

        <div className="hidden md:flex items-center gap-3 shrink-0">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-500/15 text-amber-300 border border-amber-400/25 text-xs font-medium whitespace-nowrap">
            <Radio className="w-3.5 h-3.5 animate-pulse" />
            Simulated GPS
          </span>

          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden lg:inline-flex items-center gap-1 text-xs text-teal-300 font-semibold">
                <ShieldCheck className="w-3.5 h-3.5" />
                {user.role.toUpperCase()}
              </span>
              <button
                onClick={logout}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-navy-800 hover:bg-navy-700 text-xs font-medium text-slate-200 whitespace-nowrap transition-colors"
                title={`Signed in as ${user.email}`}
              >
                <LogOut className="w-3.5 h-3.5" />
                Logout
              </button>
            </div>
          ) : (
            <Link
              to="/admin/login"
              className="px-4 py-2 rounded-xl bg-white text-navy-900 hover:bg-slate-100 text-xs font-bold whitespace-nowrap shadow-sm transition-colors"
            >
              Admin Login
            </Link>
          )}
        </div>

        <button
          onClick={() => setOpen(!open)}
          className="md:hidden p-2 rounded-lg hover:bg-navy-800 text-slate-200"
          aria-label="Toggle Menu"
        >
          {open ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </div>

      {open && (
        <div className="md:hidden border-t border-navy-800 bg-navy-950 px-4 py-3 space-y-1.5">
          {[
            ...NAV_ITEMS,
            ...(user && (user.role === 'admin' || user.role === 'operator')
              ? [{ to: '/admin', label: 'Admin' }]
              : []),
          ].map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `block px-3.5 py-2.5 rounded-lg text-sm font-medium ${
                  isActive ? 'bg-teal-600 text-white' : 'text-slate-200 hover:bg-navy-800'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
          <div className="pt-2 border-t border-navy-800">
            {user ? (
              <button
                onClick={() => {
                  logout();
                  setOpen(false);
                }}
                className="w-full px-3.5 py-2 rounded-lg bg-navy-800 text-slate-200 text-sm font-medium"
              >
                Logout ({user.role})
              </button>
            ) : (
              <Link
                to="/admin/login"
                onClick={() => setOpen(false)}
                className="block w-full px-3.5 py-2 rounded-lg bg-white text-navy-900 text-sm font-bold text-center"
              >
                Admin Login
              </Link>
            )}
          </div>
        </div>
      )}
    </header>
  );
};
