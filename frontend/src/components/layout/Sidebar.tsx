/**
 * OraVisionAI — Role-Aware Navigation Sidebar
 */

import React, { useState, useEffect } from 'react';
import { listDentistVerifications } from '../../api/adminEndpoints';
import { Link, useLocation } from 'react-router-dom';
import {
  LayoutDashboard,
  FileSearch,
  PlusCircle,
  Calendar,
  Video,
  Users,
  ShieldCheck,
  Stethoscope,
  UserCheck,
  MessageSquare,
  BookOpen,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';
import { UserRole } from '../../types/domain';

export interface SidebarProps {
  role: UserRole;
  isOpen?: boolean;
  collapsed?: boolean;
  onToggleCollapsed?: () => void;
}

interface NavItem {
  name: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  badge?: string;
  disabled?: boolean;
}

export const Sidebar: React.FC<SidebarProps> = ({ role, isOpen = true, collapsed = false, onToggleCollapsed }) => {
  const { pathname } = useLocation();
  const patientNav: NavItem[] = [
    { name: 'Dashboard', href: '/patient/dashboard', icon: LayoutDashboard },
    { name: 'New Screening', href: '/patient/screenings/new', icon: PlusCircle },
    { name: 'My Screenings', href: '/patient/screenings', icon: FileSearch },
    { name: 'Find a Dentist', href: '/patient/dentists', icon: Stethoscope },
    { name: 'Appointments', href: '/patient/appointments', icon: Calendar },
    { name: 'Teleconsultations', href: '/patient/consultations', icon: Video },
    { name: 'Messages', href: '/patient/messages', icon: MessageSquare },
  ];

  const dentistNav: NavItem[] = [
    { name: 'Clinical Workspace', href: '/dentist/dashboard', icon: Stethoscope },
    { name: 'Appointments & Cases', href: '/dentist/appointments', icon: Calendar },
    { name: 'Clinical Reference', href: '/dentist/reference', icon: BookOpen },
    { name: 'My Profile', href: '/dentist/profile', icon: Users },
    { name: 'Messages', href: '/dentist/messages', icon: MessageSquare },
  ];

  const [pendingVerificationsCount, setPendingVerificationsCount] = useState<number | null>(null);

  useEffect(() => {
    if (role !== 'admin') return;
    let isMounted = true;
    const fetchPending = async () => {
      try {
        const res = await listDentistVerifications({ status: 'pending', page_size: 1 });
        if (isMounted) setPendingVerificationsCount(res.total);
      } catch {
        // Non-blocking for sidebar
      }
    };
    fetchPending();
    return () => {
      isMounted = false;
    };
  }, [role]);

  const adminNav: NavItem[] = [
    { name: 'Platform Overview', href: '/admin/dashboard', icon: LayoutDashboard },
    {
      name: 'Dentist Verifications',
      href: '/admin/verifications',
      icon: UserCheck,
      badge: pendingVerificationsCount !== null && pendingVerificationsCount > 0 ? String(pendingVerificationsCount) : undefined,
    },
    { name: 'Audit Logs', href: '/admin/audit-logs', icon: ShieldCheck },
    { name: 'Screening Analytics', href: '/admin/analytics/screenings', icon: FileSearch },
    { name: 'AI Telemetry', href: '/admin/analytics/ai-telemetry', icon: Stethoscope },
    { name: 'Telehealth Analytics', href: '/admin/analytics/telehealth', icon: Video },
    { name: 'AI Model Registry', href: '/admin/ai-models', icon: Users },
  ];

  const items = role === 'admin' ? adminNav : role === 'dentist' ? dentistNav : patientNav;
  const activeHref = items
    .filter((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0]?.href;

  return (
    <aside
      className={`fixed bottom-0 left-0 top-16 z-20 flex shrink-0 flex-col border-r border-slate-200 bg-white transition-[width,transform] duration-300 md:sticky md:bottom-auto md:h-[calc(100dvh-4rem)] md:self-start md:translate-x-0 ${
        collapsed ? 'w-[76px]' : 'w-64'
      } ${
        isOpen ? 'translate-x-0' : '-translate-x-full'
      }`}
      aria-label="Sidebar navigation"
    >
      <div className={`flex flex-1 flex-col overflow-y-auto py-4 ${collapsed ? 'items-center bg-white' : 'px-4 py-6'}`}>
        <div className={`mb-4 flex h-14 w-full shrink-0 items-center ${collapsed ? 'justify-center' : 'justify-between px-3'}`}>
          {collapsed ? (
            <span className="sr-only">Compact navigation</span>
          ) : (
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                {role === 'admin' ? 'Administration' : role === 'dentist' ? 'Dental Clinic' : 'Patient Care'}
              </p>
              <p className="mt-1 text-sm font-semibold text-slate-800">Workspace navigation</p>
            </div>
          )}
          {onToggleCollapsed && (
            <button
              type="button"
              onClick={onToggleCollapsed}
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              className={`flex h-8 w-8 items-center justify-center rounded-full outline-none transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-clinical-500 focus-visible:ring-offset-2 ${
                collapsed
                  ? 'bg-clinical-50 text-clinical-700 shadow-sm hover:bg-clinical-100'
                  : 'text-slate-400 hover:bg-clinical-50 hover:text-clinical-800'
              }`}
            >
              {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
            </button>
          )}
        </div>
        <nav className={`w-full ${collapsed ? 'space-y-3 px-3' : 'space-y-1'}`}>
          {items.map((item) => {
            const Icon = item.icon;
            if (item.disabled) {
              return (
                <div
                  key={item.name}
                  className={`flex items-center justify-between rounded-lg text-sm font-medium text-slate-400 cursor-not-allowed opacity-60 ${collapsed ? 'justify-center px-2 py-3' : 'px-3 py-2'}`}
                  aria-disabled="true"
                  title={collapsed ? item.name : undefined}
                >
                  <div className={collapsed ? 'flex w-full items-center justify-center' : 'flex items-center gap-3'}>
                    <Icon className="h-4 w-4" />
                    {!collapsed && <span>{item.name}</span>}
                  </div>
                  {item.badge && !collapsed && (
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-500">
                      {item.badge}
                    </span>
                  )}
                </div>
              );
            }

            return (
              <Link
                key={item.name}
                to={item.href}
                aria-current={activeHref === item.href ? 'page' : undefined}
                title={collapsed ? item.name : undefined}
                className={
                  `flex items-center justify-between rounded-xl text-sm font-medium transition-all duration-200 ${collapsed ? 'mx-auto w-11 justify-center px-0 py-3' : 'px-3 py-3'} ${
                    activeHref === item.href
                      ? collapsed
                        ? 'bg-clinical-500 text-clinical-900'
                        : 'bg-clinical-500 text-clinical-900 font-bold shadow-[0_0_0_3px_#d8f5ef]'
                      : collapsed
                        ? 'text-slate-500 hover:bg-clinical-50 hover:text-clinical-800'
                        : 'text-slate-700 hover:bg-clinical-50 hover:text-clinical-800'
                  }`
                }
              >
                <div className={collapsed ? 'flex w-full items-center justify-center' : 'flex items-center gap-3'}>
                  <Icon className="h-4 w-4" />
                  {!collapsed && <span>{item.name}</span>}
                </div>
                {item.badge && !collapsed && (
                  <span className="rounded bg-clinical-100 px-1.5 py-0.5 text-[10px] font-semibold text-clinical-800">
                    {item.badge}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
      </div>
    </aside>
  );
};

export default Sidebar;
