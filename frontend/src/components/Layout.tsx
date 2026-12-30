import { useEffect, useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  Bell,
  ClipboardList,
  LayoutDashboard,
  Leaf,
  LogOut,
  Package,
  PlusCircle,
  ShieldCheck,
  Truck,
  Users,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { api } from '../lib/api';
import type { NotificationItem } from '../types';

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [notifs, setNotifs] = useState<NotificationItem[]>([]);
  const [showNotifs, setShowNotifs] = useState(false);

  const loadNotifications = async () => {
    try {
      setNotifs(await api.notifications());
    } catch {
      // ignore transient errors
    }
  };

  useEffect(() => {
    if (user) void loadNotifications();
  }, [user]);

  if (!user) return <>{children}</>;

  const unread = notifs.filter((n) => !n.is_read).length;

  const navItems = [
    { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, show: true },
    { to: '/donations', label: 'Donations', icon: Package, show: true },
    { to: '/donations/new', label: 'New Donation', icon: PlusCircle, show: user.role === 'DONOR' || user.role === 'ADMIN' },
    { to: '/requests', label: 'Requests', icon: ClipboardList, show: user.role !== 'VOLUNTEER' },
    { to: '/pickups', label: 'Pickups & Delivery', icon: Truck, show: true },
    {
      to: '/admin',
      label: 'Admin Panel',
      icon: ShieldCheck,
      show: user.role === 'ADMIN' || user.role === 'OPERATIONS_MANAGER',
    },
    {
      to: '/organizations',
      label: 'Organizations',
      icon: Users,
      show: user.role === 'DONOR' || user.role === 'NGO' || user.role === 'ADMIN' || user.role === 'OPERATIONS_MANAGER',
    },
  ].filter((item) => item.show);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const handleMarkRead = async (id: number) => {
    await api.markNotificationRead(id);
    await loadNotifications();
  };

  return (
    <div className="flex min-h-screen bg-[#f6f8f7]">
      {/* Sidebar */}
      <aside className="hidden w-64 flex-col bg-charcoal text-slate-200 md:flex">
        <div className="flex items-center gap-2.5 border-b border-slate-700/70 px-6 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-600 text-white">
            <Leaf className="h-5 w-5" />
          </div>
          <div>
            <Link to="/dashboard" className="text-lg font-bold tracking-tight text-white">
              FoodLoop
            </Link>
            <p className="text-[11px] uppercase tracking-wider text-emerald-300">
              {user.role.replaceAll('_', ' ')}
            </p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/donations'}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'bg-brand-600 text-white'
                      : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-slate-700/70 p-4">
          <div className="mb-3 px-2">
            <p className="truncate text-sm font-semibold text-white">{user.full_name}</p>
            <p className="truncate text-xs text-slate-400">{user.email}</p>
          </div>
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-6">
          <div className="flex items-center gap-2 md:hidden">
            <Leaf className="h-5 w-5 text-brand-600" />
            <span className="font-bold text-slate-900">FoodLoop</span>
          </div>
          <div className="hidden text-sm text-slate-500 md:block">
            Live Food Rescue &amp; Redistribution Workspace
          </div>

          <div className="relative flex items-center gap-3">
            <button
              onClick={() => {
                setShowNotifs((v) => !v);
                void loadNotifications();
              }}
              className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
              aria-label="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unread > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-brand-600 px-1 text-[10px] font-bold text-white">
                  {unread}
                </span>
              )}
            </button>

            <button
              onClick={handleLogout}
              className="btn-secondary px-3 py-1.5 text-xs md:hidden"
            >
              Sign Out
            </button>

            {showNotifs && (
              <div className="absolute right-0 top-12 z-30 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl">
                <div className="mb-2 flex items-center justify-between border-b border-slate-100 pb-2">
                  <span className="text-sm font-semibold text-slate-900">Notifications</span>
                  <button
                    className="text-xs text-slate-500 hover:text-slate-700"
                    onClick={() => setShowNotifs(false)}
                  >
                    Close
                  </button>
                </div>
                {notifs.length === 0 ? (
                  <p className="py-4 text-center text-xs text-slate-500">No notifications yet.</p>
                ) : (
                  <div className="max-h-72 space-y-2 overflow-y-auto">
                    {notifs.map((n) => (
                      <div
                        key={n.id}
                        className={`rounded-lg border p-2.5 text-xs ${
                          n.is_read ? 'border-slate-100 bg-white' : 'border-emerald-200 bg-emerald-50'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <p className="font-semibold text-slate-900">{n.title}</p>
                          {!n.is_read && (
                            <button
                              onClick={() => void handleMarkRead(n.id)}
                              className="shrink-0 font-semibold text-brand-700 hover:underline"
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                        <p className="mt-1 text-slate-600">{n.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        {/* Mobile Nav */}
        <nav className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 md:hidden">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/donations'}
              className={({ isActive }) =>
                `whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  isActive ? 'bg-brand-600 text-white' : 'bg-slate-100 text-slate-700'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
