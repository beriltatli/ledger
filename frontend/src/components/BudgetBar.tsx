import { TriangleAlert } from 'lucide-react'
import type { Budget } from '../api/types'
import { Amount } from './Amount'

export function BudgetBar({ budget }: { budget: Budget }) {
  const percent = Math.round((budget.spent_minor / budget.limit_minor) * 100)
  const { is_over_budget: over, currency } = budget
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
        <span className="font-medium">{budget.category_name}</span>
        <span className="text-muted text-sm">
          <Amount minor={budget.spent_minor} currency={currency} className="text-ink" /> of{' '}
          <Amount minor={budget.limit_minor} currency={currency} />
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={`${budget.category_name} budget`}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={Math.max(0, Math.min(percent, 100))}
        aria-valuetext={`${percent}% spent`}
        className="bg-neutral-soft h-2 overflow-hidden rounded-full"
      >
        <div
          className={`h-full rounded-full ${over ? 'bg-negative' : 'bg-accent'}`}
          style={{ width: `${Math.max(0, Math.min(percent, 100))}%` }}
        />
      </div>
      <p className="mt-1.5 flex items-center gap-1.5 text-[13px]">
        {over ? (
          <span className="text-negative inline-flex items-center gap-1 font-medium">
            <TriangleAlert size={14} aria-hidden />
            Over budget by <Amount minor={-budget.remaining_minor} currency={currency} />
          </span>
        ) : (
          <span className="text-muted">
            <Amount minor={budget.remaining_minor} currency={currency} /> left
          </span>
        )}
      </p>
    </div>
  )
}
