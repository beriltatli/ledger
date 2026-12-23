import { Download } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { api } from '../api/client'
import { useAccounts, useIncomeExpense, useNetWorth, useSave, useSpending } from '../api/hooks'
import { Amount } from '../components/Amount'
import { CurrencySelect } from '../components/CurrencySelect'
import { IncomeExpenseChart, NetWorthChart, SpendingBars } from '../components/charts'
import { Button, Card, Empty, ErrorNote, Field, Input, Loaded, PageHeader } from '../components/ui'
import { addMonths, formatDate, formatMonth, monthEnd, monthStart, today } from '../lib/dates'
import type { Currency } from '../lib/money'

export default function ReportsPage() {
  const now = today()
  const [from, setFrom] = useState(() => addMonths(monthStart(now), -5))
  const [to, setTo] = useState(() => monthEnd(now))
  const [currency, setCurrency] = useState<Currency>('TRY')
  const accounts = useAccounts()
  const period = { date_from: from, date_to: to, currency }
  const flows = useIncomeExpense(period)
  const spending = useSpending(period)
  const netWorth = useNetWorth(period)
  const download = useSave((name: string) =>
    api.download(`/reports/${name}/export`, period, `${name}.csv`),
  )
  const exportButton = (name: string, label: string) => (
    <Button
      variant="secondary"
      aria-label={`Export ${label} as CSV`}
      disabled={download.isPending}
      onClick={() => download.mutate(name)}
    >
      <Download size={16} aria-hidden /> CSV
    </Button>
  )

  return (
    <>
      <PageHeader title="Reports">
        <CurrencySelect accounts={accounts.data} value={currency} onChange={setCurrency} />
        <Field label="From">
          <Input
            type="date"
            value={from}
            max={to}
            onChange={(event) => event.target.value && setFrom(event.target.value)}
          />
        </Field>
        <Field label="To">
          <Input
            type="date"
            value={to}
            min={from}
            onChange={(event) => event.target.value && setTo(event.target.value)}
          />
        </Field>
      </PageHeader>
      <ErrorNote error={download.error} />

      <div className="flex flex-col gap-6">
        <Card
          title="Income and expenses"
          caption="By month"
          action={exportButton('income-expense', 'income and expenses')}
        >
          <Loaded query={flows} height={260}>
            {({ months }) => (
              <div className="grid gap-8 lg:grid-cols-2">
                <IncomeExpenseChart months={months} currency={currency} />
                <Table
                  head={['Month', 'Income', 'Expenses', 'Net']}
                  rows={months.map((item) => [
                    formatMonth(item.month),
                    <Amount key="i" minor={item.income_minor} currency={currency} />,
                    <Amount key="e" minor={item.expense_minor} currency={currency} />,
                    <Amount key="n" minor={item.net_minor} currency={currency} income />,
                  ])}
                />
              </div>
            )}
          </Loaded>
        </Card>

        <Card
          title="Net worth"
          caption="End of each month"
          action={exportButton('net-worth', 'net worth')}
        >
          <Loaded query={netWorth} height={260}>
            {({ points }) => (
              <div className="grid gap-8 lg:grid-cols-2">
                <NetWorthChart points={points} currency={currency} />
                <Table
                  head={['Date', 'Assets', 'Liabilities', 'Net worth']}
                  rows={points.map((point) => [
                    formatDate(point.date),
                    <Amount key="a" minor={point.assets_minor} currency={currency} />,
                    <Amount key="l" minor={point.liabilities_minor} currency={currency} />,
                    <Amount key="n" minor={point.net_worth_minor} currency={currency} />,
                  ])}
                />
              </div>
            )}
          </Loaded>
        </Card>

        <Card
          title="Spending by category"
          caption={`${formatDate(from)} to ${formatDate(to)}`}
          action={exportButton('spending-by-category', 'spending by category')}
        >
          <Loaded query={spending} height={260}>
            {({ categories }) =>
              categories.length ? (
                <SpendingBars categories={categories} currency={currency} />
              ) : (
                <Empty>No spending in this period.</Empty>
              )
            }
          </Loaded>
        </Card>
      </div>
    </>
  )
}

function Table({ head, rows }: { head: string[]; rows: ReactNode[][] }) {
  return (
    <div className="max-h-72 overflow-auto">
      <table className="w-full text-sm">
        <thead className="text-muted">
          <tr>
            {head.map((label, index) => (
              <th
                key={label}
                className={`pb-2 pl-3 font-medium first:pl-0 ${index ? 'text-right' : 'text-left'}`}
              >
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-rule border-t">
              {row.map((cell, column) => (
                <td
                  key={column}
                  className={`py-2 pl-3 whitespace-nowrap first:pl-0 ${column ? 'text-right' : ''}`}
                >
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
