import { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { clsx } from 'clsx';
import {
  LayoutDashboard,
  Calendar,
  BookOpen,
  BarChart3,
  CalendarClock,
  Bot,
  Upload,
  Settings,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

const navigation = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Calendar', href: '/calendar', icon: Calendar },
  { name: 'Subjects', href: '/subjects', icon: BookOpen },
  { name: 'Analytics', href: '/analytics', icon: BarChart3 },
  { name: 'Planner', href: '/planner', icon: CalendarClock },
  { name: 'Assistant', href: '/assistant', icon: Bot },
  { name: 'Import', href: '/import', icon: Upload },
  { name: 'Settings', href: '/settings', icon: Settings },
];

export function Sidebar({ collapsed, onToggleCollapse }) {
  const location = useLocation();

  return (
    <aside
      className={clsx(
        'fixed left-0 top-0 z-40 h-screen bg-surface border-r border-border transition-all duration-200 flex flex-col',
        collapsed ? 'w-16' : 'w-64'
      )}
      aria-label="Main navigation"
    >
      <div className="flex items-center justify-between h-16 px-4 border-b border-border">
        {!collapsed && (
          <span className="font-semibold text-lg text-text">AcademicOS</span>
        )}
        <button
          onClick={onToggleCollapse}
          className="btn-ghost btn-sm p-1 rounded-lg hover:bg-muted/50"
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        >
          {collapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Navigation">
        {navigation.map((item) => {
          const isActive = location.pathname === item.href || (item.href !== '/' && location.pathname.startsWith(item.href));
          return (
            <NavLink
              key={item.name}
              to={item.href}
              className={({ isActive: active }) => clsx(
                'sidebar-link',
                active && 'sidebar-link-active',
                collapsed && 'justify-center px-2'
              )}
              aria-current={isActive ? 'page' : undefined}
              title={collapsed ? item.name : undefined}
            >
              <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
              {!collapsed && <span>{item.name}</span>}
            </NavLink>
          );
        })}
      </nav>

      <div className="p-3 border-t border-border">
        {!collapsed && (
          <p className="text-xs text-muted text-center">AcademicOS v1.0.0</p>
        )}
      </div>
    </aside>
  );
}