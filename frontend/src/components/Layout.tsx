import { useQuery } from '@tanstack/react-query'
import {
  ArrowLeftRight,
  ChartNoAxesColumn,
  FileUp,
  LayoutDashboard,
  LogOut,
  Menu,
  Repeat,
  Tags,
  Target,
  Wallet,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet } from 'react-router'
import { api } from '../api/client'
import type { User } from '../api/types'
import { useAuth } from '../auth/context'
import { Logo } from './Logo'
import { IconButton } from './ui'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/transactions', label: 'Transactions', icon: ArrowLeftRight },
  { to: '/accounts', label: 'Accounts', icon: Wallet },
  { to: '/budgets', label: 'Budgets', icon: Target },
  { to: '/reports', label: 'Reports', icon: ChartNoAxesColumn },
  { to: '/recurring', label: 'Recurring', icon: Repeat },
  { to: '/categories', label: 'Categories', icon: Tags },
  { to: '/import', label: 'Import CSV', icon: FileUp },
]

export function Layout() {
  const { logout } = useAuth()
  const [open, setOpen] = useState(false)
  const { data: user } = useQuery({ queryKey: ['me'], queryFn: () => api.get<User>('/auth/me') })

  return (
    <div className="lg:grid lg:min-h-dvh lg:grid-cols-[240px_minmax(0,1fr)]">
      <aside className="bg-ground sticky top-0 z-10 flex flex-col px-4 py-3 lg:h-dvh lg:py-8">
        <div className="flex items-center justify-between lg:px-3">
          <Logo />
          <IconButton
            label={open ? 'Close menu' : 'Open menu'}
            aria-expanded={open}
            className="lg:hidden"
            onClick={() => setOpen(!open)}
          >
            {open ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
          </IconButton>
        </div>
        <div className={`${open ? 'flex' : 'hidden'} flex-1 flex-col lg:flex`}>
          <nav aria-label="Main" className="mt-4 flex flex-col gap-0.5 lg:mt-8">
            {NAV.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                onClick={() => setOpen(false)}
                className={({ isActive }) =>
                  `rounded-control flex h-10 items-center gap-3 px-3 text-sm lg:h-9 ${
                    isActive ? 'bg-neutral-soft font-semibold' : 'text-muted hover:text-ink'
                  }`
                }
              >
                <Icon size={16} strokeWidth={1.75} aria-hidden />
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="mt-6 flex items-center justify-between gap-2 pl-3 lg:mt-auto">
            <div className="min-w-0 text-sm">
              <p className="truncate font-medium">{user?.full_name}</p>
              <p className="text-muted truncate text-[13px]">{user?.email}</p>
            </div>
            <IconButton label="Log out" onClick={logout}>
              <LogOut size={16} aria-hidden />
            </IconButton>
          </div>
        </div>
      </aside>
      <main className="mx-auto w-full max-w-[1240px] px-4 py-4 lg:px-8 lg:py-8">
        <Outlet />
      </main>
    </div>
  )
}
