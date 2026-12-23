import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { MonthlyFlow, NetWorthPoint } from '../api/types'
import { formatDate, formatMonth, formatMonthShort } from '../lib/dates'
import { formatMoney, formatRounded, type Currency } from '../lib/money'

const TICK = { fill: '#5c6064', fontSize: 13 }
const compact = new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 })
const axisMoney = (minor: number) => compact.format(minor / 100)

interface TooltipRow {
  name: string
  value: number
  color?: string
}

function TooltipBox({
  title,
  rows,
  currency,
}: {
  title: string
  rows: TooltipRow[]
  currency: Currency
}) {
  return (
    <div className="border-line bg-surface rounded-xl border px-3 py-2 text-sm shadow-lg">
      <p className="mb-1 font-semibold">{title}</p>
      {rows.map((row) => (
        <p key={row.name} className="flex items-center justify-between gap-6">
          <span className="text-muted flex items-center gap-2">
            {row.color && <span className="size-2 rounded-sm" style={{ background: row.color }} />}
            {row.name}
          </span>
          <span className="tabular font-medium">{formatMoney(row.value, currency)}</span>
        </p>
      ))}
    </div>
  )
}

const INCOME = 'var(--color-chart-income)'
const EXPENSE = 'var(--color-chart-expense)'

export function IncomeExpenseChart({
  months,
  currency,
}: {
  months: MonthlyFlow[]
  currency: Currency
}) {
  return (
    <figure>
      <figcaption className="text-muted mb-3 flex gap-5 text-sm">
        <span className="flex items-center gap-2">
          <span className="bg-chart-income size-2.5 rounded-sm" /> Income
        </span>
        <span className="flex items-center gap-2">
          <span className="bg-chart-expense size-2.5 rounded-sm" /> Expenses
        </span>
      </figcaption>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={months} barGap={2} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="#eef0f2" />
          <XAxis
            dataKey="month"
            tickFormatter={formatMonthShort}
            tick={TICK}
            tickLine={false}
            axisLine={false}
          />
          <YAxis
            tickFormatter={axisMoney}
            tick={TICK}
            tickLine={false}
            axisLine={false}
            width={48}
            tickCount={4}
          />
          <Tooltip
            cursor={{ fill: '#f3f5f7' }}
            content={({ active, payload }) => {
              const flow = payload?.[0]?.payload as MonthlyFlow | undefined
              if (!active || !flow) return null
              return (
                <TooltipBox
                  title={formatMonth(flow.month)}
                  currency={currency}
                  rows={[
                    { name: 'Income', value: flow.income_minor, color: INCOME },
                    { name: 'Expenses', value: flow.expense_minor, color: EXPENSE },
                    { name: 'Net', value: flow.net_minor },
                  ]}
                />
              )
            }}
          />
          <Bar
            dataKey="income_minor"
            fill={INCOME}
            radius={[4, 4, 0, 0]}
            maxBarSize={22}
            isAnimationActive={false}
          />
          <Bar
            dataKey="expense_minor"
            fill={EXPENSE}
            radius={[4, 4, 0, 0]}
            maxBarSize={22}
            isAnimationActive={false}
          />
        </BarChart>
      </ResponsiveContainer>
    </figure>
  )
}

export function NetWorthChart({
  points,
  currency,
}: {
  points: NetWorthPoint[]
  currency: Currency
}) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={points} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke="#eef0f2" />
        <XAxis
          dataKey="date"
          tickFormatter={formatMonthShort}
          tick={TICK}
          tickLine={false}
          axisLine={false}
          padding={{ left: 12, right: 12 }}
        />
        <YAxis
          tickFormatter={axisMoney}
          tick={TICK}
          tickLine={false}
          axisLine={false}
          width={48}
          tickCount={4}
        />
        <Tooltip
          cursor={{ stroke: '#d6d9dd' }}
          content={({ active, payload }) => {
            const point = payload?.[0]?.payload as NetWorthPoint | undefined
            if (!active || !point) return null
            return (
              <TooltipBox
                title={formatDate(point.date)}
                currency={currency}
                rows={[
                  { name: 'Assets', value: point.assets_minor },
                  { name: 'Liabilities', value: point.liabilities_minor },
                  { name: 'Net worth', value: point.net_worth_minor, color: INCOME },
                ]}
              />
            )
          }}
        />
        <Line
          dataKey="net_worth_minor"
          stroke={INCOME}
          strokeWidth={2}
          dot={{ r: 4, fill: INCOME, stroke: '#fff', strokeWidth: 2 }}
          activeDot={{ r: 5, stroke: '#fff', strokeWidth: 2 }}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  )
}

/** Horizontal bars with every value labelled, so it doubles as its own table. */
export function SpendingBars({
  categories,
  currency,
  limit,
}: {
  categories: { category_id: number | null; category_name: string; amount_minor: number }[]
  currency: Currency
  limit?: number
}) {
  const shown = categories.slice(0, limit)
  const rest = categories.slice(shown.length)
  const max = Math.max(1, ...categories.map((item) => item.amount_minor))
  return (
    <ul className="flex flex-col gap-3">
      {shown.map((item) => (
        <li key={item.category_id ?? 'none'} className="text-sm">
          <div className="mb-1 flex justify-between gap-4">
            <span>{item.category_name}</span>
            <span className="tabular font-medium">{formatMoney(item.amount_minor, currency)}</span>
          </div>
          <div
            className="bg-accent h-2 rounded-r"
            style={{ width: `${Math.max(0, (item.amount_minor / max) * 100)}%` }}
          />
        </li>
      ))}
      {rest.length > 0 && (
        <li className="text-muted text-sm">
          {rest.length} more {rest.length === 1 ? 'category' : 'categories'},{' '}
          {formatRounded(
            rest.reduce((sum, item) => sum + item.amount_minor, 0),
            currency,
          )}
        </li>
      )}
    </ul>
  )
}
