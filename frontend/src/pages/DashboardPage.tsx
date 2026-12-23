import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'
import {
  useAccounts,
  useBudgets,
  useIncomeExpense,
  useNetWorth,
  useSpending,
  useTransactions,
} from '../api/hooks'
import type { Account, Budget, Transaction } from '../api/types'
import { Amount } from '../components/Amount'
import { BudgetBar } from '../components/BudgetBar'
import { CurrencySelect } from '../components/CurrencySelect'
import { TransactionModal } from '../components/TransactionModal'
import { TransactionTable } from '../components/TransactionTable'
import { IncomeExpenseChart, NetWorthChart, SpendingBars } from '../components/charts'
import { Button, Card, Empty, Loaded, PageHeader } from '../components/ui'
import { addMonths, formatMonth, monthEnd, monthStart, today } from '../lib/dates'
import { formatRounded, type Currency } from '../lib/money'

/** The one fact about this month that most needs attention. */
function finding(budgets: Budget[] | undefined): string {
  if (!budgets) return ' '
  if (budgets.length === 0) return 'No budgets are set for this month.'
  const over = budgets.filter((budget) => budget.is_over_budget)
  if (over.length === 0) return `All ${budgets.length} budgets are on track.`
  const worst = over.reduce((a, b) => (a.remaining_minor < b.remaining_minor ? a : b))
  const amount = formatRounded(-worst.remaining_minor, worst.currency)
  const others = over.length - 1
  const rest = others ? ` ${others} more ${others === 1 ? 'budget is' : 'budgets are'} over.` : ''
  return `${worst.category_name} is ${amount} over budget.${rest}`
}

const usage = (budget: Budget) => budget.spent_minor / budget.limit_minor

const seeAll = (to: string, label: string) => (
  <Link to={to} className="text-accent shrink-0 text-sm font-semibold hover:underline">
    {label}
  </Link>
)

export default function DashboardPage() {
  const [currency, setCurrency] = useState<Currency>('TRY')
  const [selected, setSelected] = useState<Transaction | 'new' | null>(null)
  const now = today()
  const month = monthStart(now)
  const thisMonth = { date_from: month, date_to: monthEnd(now), currency }
  const halfYear = { ...thisMonth, date_from: addMonths(month, -5) }

  const accounts = useAccounts()
  const budgets = useBudgets(month, currency)
  const flows = useIncomeExpense(halfYear)
  const netWorth = useNetWorth(halfYear)
  const spending = useSpending(thisMonth)
  const recent = useTransactions({ page_size: 6, sort: '-date', date_to: now })

  return (
    <>
      <PageHeader title={formatMonth(now)} subtitle={finding(budgets.data)}>
        <CurrencySelect accounts={accounts.data} value={currency} onChange={setCurrency} />
        <Button onClick={() => setSelected('new')}>
          <Plus size={16} aria-hidden /> Add transaction
        </Button>
      </PageHeader>

      <div className="grid items-start gap-6 xl:grid-cols-[300px_minmax(0,1fr)]">
        <Card className="xl:sticky xl:top-8">
          <Loaded query={accounts} height={420}>
            {(items) => <NetWorthTree accounts={items} currency={currency} />}
          </Loaded>
        </Card>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card title="Income and expenses" caption="Last six months">
            <Loaded query={flows} height={300}>
              {({ months }) => {
                const current = months[months.length - 1]
                return (
                  <>
                    <dl className="mb-5 flex gap-8">
                      <Figure label="Income this month">
                        <Amount minor={current.income_minor} currency={currency} income />
                      </Figure>
                      <Figure label="Spent this month">
                        <Amount minor={current.expense_minor} currency={currency} />
                      </Figure>
                    </dl>
                    <IncomeExpenseChart months={months} currency={currency} />
                  </>
                )
              }}
            </Loaded>
          </Card>

          <Card title="Budgets" caption="Closest to the limit" action={seeAll('/budgets', 'All')}>
            <Loaded query={budgets} height={300}>
              {(items) =>
                items.length ? (
                  <div className="flex flex-col gap-5">
                    {[...items]
                      .sort((a, b) => usage(b) - usage(a))
                      .slice(0, 5)
                      .map((budget) => (
                        <BudgetBar key={budget.id} budget={budget} />
                      ))}
                  </div>
                ) : (
                  <Empty action={seeAll('/budgets', 'Set a budget')}>
                    Give a category a monthly limit to follow it here.
                  </Empty>
                )
              }
            </Loaded>
          </Card>

          <Card title="Net worth over time" caption="End of each month">
            <Loaded query={netWorth} height={220}>
              {({ points }) => <NetWorthChart points={points} currency={currency} />}
            </Loaded>
          </Card>

          <Card
            title="Spending by category"
            caption="This month"
            action={seeAll('/reports', 'Reports')}
          >
            <Loaded query={spending} height={220}>
              {({ categories }) =>
                categories.length ? (
                  <SpendingBars categories={categories} currency={currency} limit={5} />
                ) : (
                  <Empty>Nothing spent yet this month.</Empty>
                )
              }
            </Loaded>
          </Card>

          <Card
            title="Latest transactions"
            className="lg:col-span-2"
            action={seeAll('/transactions', 'All')}
          >
            <Loaded query={recent}>
              {({ items }) =>
                items.length ? (
                  <TransactionTable
                    transactions={items}
                    accounts={accounts.data ?? []}
                    onSelect={setSelected}
                  />
                ) : (
                  <Empty action={seeAll('/import', 'Import a bank statement')}>
                    Add your first transaction, or bring in your history from a CSV file.
                  </Empty>
                )
              }
            </Loaded>
          </Card>
        </div>
      </div>

      {selected && (
        <TransactionModal
          transaction={selected === 'new' ? undefined : selected}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  )
}

function Figure({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted text-sm">{label}</dt>
      <dd className="text-2xl font-semibold tracking-tight">{children}</dd>
    </div>
  )
}

/** Net worth together with the accounts that make it up: assets minus liabilities. */
function NetWorthTree({ accounts, currency }: { accounts: Account[]; currency: Currency }) {
  const group = (type: Account['type']) => {
    const all = accounts.filter((a) => a.type === type && a.currency === currency)
    return {
      total: all.reduce((sum, account) => sum + account.balance_minor, 0),
      // Archived accounts still count while they hold money.
      shown: all.filter((account) => !account.is_archived || account.balance_minor !== 0),
    }
  }
  const assets = group('asset')
  const liabilities = group('liability')
  return (
    <>
      <h2 className="text-muted text-sm font-medium">Net worth</h2>
      <p className="mb-7 text-[32px] leading-tight font-semibold tracking-tight">
        <Amount minor={assets.total - liabilities.total} currency={currency} />
      </p>
      {[
        { label: 'What you own', ...assets },
        { label: 'What you owe', ...liabilities },
      ].map(({ label, total, shown }) => (
        <section key={label} className="mt-6">
          <h3 className="flex justify-between gap-3 text-sm font-semibold">
            {label} <Amount minor={total} currency={currency} />
          </h3>
          <ul className="text-muted mt-2 text-sm">
            {shown.map((account) => (
              <li key={account.id}>
                <Link
                  to={`/transactions?account_id=${account.id}`}
                  className="hover:text-ink flex justify-between gap-3 py-1.5"
                >
                  <span className="truncate">{account.name}</span>
                  <Amount minor={account.balance_minor} currency={currency} />
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  )
}
