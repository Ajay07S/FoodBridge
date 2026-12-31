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
  ChevronRight,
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
      // Ignore transient errors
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
    {
      to: '/donations/new',
      label: 'New Donation',
      icon: PlusCircle,
      show: user.role === 'DONOR' || user.role === 'ADMIN',
    },
    {
      to: '/requests',
      label: 'Requests',
      icon: ClipboardList,
      show: user.role !== 'VOLUNTEER',
    },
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
      show:
        user.role === 'DONOR' ||
        user.role === 'NGO' ||
        user.role === 'ADMIN' ||
        user.role === 'OPERATIONS_MANAGER',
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
    <div className="flex min-h-screen bg-[#f5f7f6] text-slate-900">

      {/* Desktop Sidebar */}
      <aside className="hidden w-[260px] shrink-0 flex-col border-r border-slate-800 bg-[#14251f] text-slate-200 md:flex">

        {/* Brand */}
        <div className="border-b border-white/10 px-6 py-6">
          <Link to="/dashboard" className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-500 shadow-lg shadow-emerald-900/30">
              <Leaf className="h-6 w-6 text-white" />
            </div>

            <div>
              <h1 className="text-xl font-bold tracking-tight text-white">
                FoodLoop
              </h1>
              <p className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-emerald-400">
                Food Rescue Platform
              </p>
            </div>
          </Link>
        </div>

        {/* Navigation */}
        <div className="px-4 pt-7">
          <p className="mb-3 px-3 text-[10px] font-bold uppercase tracking-[0.2em] text-slate-500">
            Workspace
          </p>

          <nav className="space-y-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;

              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/donations'}
                  className={({ isActive }) =>
                    `group flex items-center justify-between rounded-xl px-3.5 py-3 text-sm font-medium transition-all duration-200 ${
                      isActive
                        ? 'bg-emerald-500 text-white shadow-md shadow-emerald-950/30'
                        : 'text-slate-400 hover:bg-white/5 hover:text-white'
                    }`
                  }
                >
                  {({ isActive }) => (
                    <>
                      <span className="flex items-center gap-3">
                        <Icon className="h-[18px] w-[18px]" />
                        {item.label}
                      </span>

                      {isActive && (
                        <ChevronRight className="h-4 w-4" />
                      )}
                    </>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* Bottom Profile */}
        <div className="mt-auto border-t border-white/10 p-4">
          <div className="mb-4 flex items-center gap-3 rounded-xl bg-white/5 p-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-500/20 text-sm font-bold text-emerald-300">
              {user.full_name.charAt(0).toUpperCase()}
            </div>

            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-white">
                {user.full_name}
              </p>
              <p className="truncate text-xs text-slate-400">
                {user.email}
              </p>
              <p className="mt-1 text-[10px] font-semibold uppercase tracking-wider text-emerald-400">
                {user.role.replaceAll('_', ' ')}
              </p>
            </div>
          </div>

          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-400 transition hover:bg-red-500/10 hover:text-red-400"
          >
            <LogOut className="h-[18px] w-[18px]" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Application */}
      <div className="flex min-w-0 flex-1 flex-col">

        {/* Top Header */}
        <header className="sticky top-0 z-20 flex h-[70px] items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 shadow-sm backdrop-blur-md sm:px-6 lg:px-8">

          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600 md:hidden">
              <Leaf className="h-5 w-5" />
            </div>

            <div>
              <p className="text-sm font-semibold text-slate-800">
                Welcome, {user.full_name.split(' ')[0]}
              </p>
              <p className="hidden text-xs text-slate-400 sm:block">
                Food Rescue & Redistribution Workspace
              </p>
            </div>
          </div>

          <div className="relative flex items-center gap-3">

            {/* Notification Button */}
            <button
              onClick={() => {
                setShowNotifs((v) => !v);
                void loadNotifications();
              }}
              className="relative rounded-xl border border-slate-200 bg-white p-2.5 text-slate-600 transition hover:border-emerald-200 hover:bg-emerald-50 hover:text-emerald-700"
              aria-label="Notifications"
            >
              <Bell className="h-[18px] w-[18px]" />

              {unread > 0 && (
                <span className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white ring-2 ring-white">
                  {unread}
                </span>
              )}
            </button>

            {/* Mobile Logout */}
            <button
              onClick={handleLogout}
              className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:bg-red-50 hover:text-red-600 md:hidden"
            >
              Sign Out
            </button>

            {/* Notification Dropdown */}
            {showNotifs && (
              <>
                <button
                  aria-label="Close notifications"
                  className="fixed inset-0 z-20 cursor-default"
                  onClick={() => setShowNotifs(false)}
                />

                <div className="absolute right-0 top-12 z-30 w-[min(340px,calc(100vw-32px))] overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">

                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        Notifications
                      </h3>
                      <p className="mt-0.5 text-xs text-slate-400">
                        {unread} unread notifications
                      </p>
                    </div>

                    <button
                      className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-500 transition hover:bg-slate-100"
                      onClick={() => setShowNotifs(false)}
                    >
                      Close
                    </button>
                  </div>

                  {notifs.length === 0 ? (
                    <div className="px-4 py-10 text-center">
                      <Bell className="mx-auto mb-2 h-7 w-7 text-slate-300" />
                      <p className="text-sm font-medium text-slate-600">
                        All caught up!
                      </p>
                      <p className="mt-1 text-xs text-slate-400">
                        No notifications yet.
                      </p>
                    </div>
                  ) : (
                    <div className="max-h-80 space-y-2 overflow-y-auto p-3">
                      {notifs.map((n) => (
                        <div
                          key={n.id}
                          className={`rounded-xl border p-3 ${
                            n.is_read
                              ? 'border-slate-100 bg-white'
                              : 'border-emerald-100 bg-emerald-50/70'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <p className="text-xs font-bold text-slate-800">
                              {n.title}
                            </p>

                            {!n.is_read && (
                              <button
                                onClick={() => void handleMarkRead(n.id)}
                                className="shrink-0 text-[11px] font-bold text-emerald-700 hover:underline"
                              >
                                Mark read
                              </button>
                            )}
                          </div>

                          <p className="mt-1 text-xs leading-relaxed text-slate-500">
                            {n.message}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
        </header>

        {/* Mobile Navigation */}
        <nav className="flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          {navItems.map((item) => {
            const Icon = item.icon;

            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/donations'}
                className={({ isActive }) =>
                  `flex shrink-0 items-center gap-2 whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold transition ${
                    isActive
                      ? 'bg-emerald-600 text-white shadow-sm'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`
                }
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </NavLink>
            );
          })}
        </nav>

        {/* Page Content */}
        <main className="w-full flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto w-full max-w-[1600px]">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}