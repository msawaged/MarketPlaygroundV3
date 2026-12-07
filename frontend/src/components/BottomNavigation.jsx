// Bottom tab bar. Five tabs: Home holds the belief box (Believe opens from it), so /chat lights Home.
import React, { useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Home, Newspaper, Brain, Target, TrendingUp } from 'lucide-react';

const ITEMS = [
  { id: 'home', label: 'Home', icon: Home, path: '/select-tool', also: ['/chat', '/basket-builder'] },
  { id: 'trending', label: 'News', icon: Newspaper, path: '/trending' },
  { id: 'brain', label: 'Brain', icon: Brain, path: '/brain' },
  { id: 'my', label: 'Beliefs', icon: Target, path: '/my' },
  { id: 'portfolio', label: 'Portfolio', icon: TrendingUp, path: '/portfolio', also: ['/close-call', '/yes-no'] },
];

/**
 * onPortfolioClick?: () => void   // Optional: intercept Portfolio to open a sheet instead of routing
 * hideOnDesktop?: boolean         // Hide on md+ screens
 * items?: Array<{ id, label, icon, path, also? }>
 */
export default function BottomNavigation({ onPortfolioClick, hideOnDesktop = false, items }) {
  const navigate = useNavigate();
  const location = useLocation();
  const navItems = items?.length ? items : ITEMS;

  const isActive = useCallback((item) => {
    const p = location.pathname;
    return [item.path, ...(item.also || [])].some((x) => x && (p === x || p.startsWith(`${x}/`)));
  }, [location.pathname]);

  return (
    <nav role="navigation" aria-label="Primary" className={`fixed bottom-0 left-0 right-0 z-[60] ${hideOnDesktop ? 'md:hidden' : ''}`}>
      <div className="absolute inset-0 bg-slate-950 border-t border-slate-800" />
      <ul className="relative max-w-lg mx-auto flex justify-around items-stretch px-2 pt-1.5 select-none"
        style={{ paddingBottom: 'calc(env(safe-area-inset-bottom, 0px) + 0.4rem)' }}>
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = isActive(item);
          const press = () => (item.id === 'portfolio' && onPortfolioClick ? onPortfolioClick() : navigate(item.path));
          return (
            <li key={item.id} className="flex-1 min-w-0">
              <button type="button" onClick={press} aria-label={item.label} aria-current={active ? 'page' : undefined}
                className={`w-full flex flex-col items-center gap-1 py-1.5 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-blue-500 transition-colors ${
                  active ? 'text-white' : 'text-slate-500 hover:text-slate-300'}`}>
                <Icon className="w-5 h-5" strokeWidth={active ? 2.2 : 1.8} aria-hidden />
                <span className={`text-[11px] leading-none whitespace-nowrap ${active ? 'font-semibold' : 'font-medium'}`}>{item.label}</span>
              </button>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
