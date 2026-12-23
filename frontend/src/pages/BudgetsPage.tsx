import { Copy, Pencil, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { useAccounts, useBudgets, useCategories, useSave } from '../api/hooks'
import type { Budget } from '../api/types'
import { Amount } from '../components/Amount'
import { BudgetBar } from '../components/BudgetBar'
import { CurrencySelect } from '../components/CurrencySelect'
import { MonthPicker } from '../components/MonthPicker'
import {
  Button,
  Card,
  Empty,
  ErrorNote,
  Field,
  IconButton,
  Input,
  Loaded,
  Modal,
  PageHeader,
  Select,
} from '../components/ui'
import { addMonths, formatMonth, monthStart, today } from '../lib/dates'
import { parseMoney, toInput, type Currency } from '../lib/money'

const AMOUNT_HINT = 'Enter a limit such as 5.000,00.'
const positive = (text: string) => {
  const minor = parseMoney(text)
  return minor !== null && minor > 0 ? minor : null
}

export function BudgetsPage() {
  const [month, setMonth] = useState(() => monthStart(today()))
  const [currency, setCurrency] = useState<Currency>('TRY')
  const [editing, setEditing] = useState<Budget | null>(null)
  const accounts = useAccounts()
  const budgets = useBudgets(month, currency)
  const copy = useSave(() =>
    api.post('/budgets/copy', { from_month: addMonths(month, -1), to_month: month }),
  )
  const remove = useSave((id: number) => api.delete(`/budgets/${id}`))
  const copyButton = (
    <Button variant="secondary" disabled={copy.isPending} onClick={() => copy.mutate()}>
      <Copy size={16} aria-hidden /> Copy from {formatMonth(addMonths(month, -1))}
    </Button>
  )

  return (
    <>
      <PageHeader title="Budgets">
        <CurrencySelect accounts={accounts.data} value={currency} onChange={setCurrency} />
        <MonthPicker month={month} onChange={setMonth} />
      </PageHeader>
      <ErrorNote error={copy.error ?? remove.error} />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <Card>
          <Loaded query={budgets} height={400}>
            {(items) =>
              items.length === 0 ? (
                <Empty action={copyButton}>
                  No budgets for {formatMonth(month)}. Add one, or start from last month.
                </Empty>
              ) : (
                <ul className="flex flex-col gap-6">
                  {items.map((budget) => (
                    <li key={budget.id} className="flex items-start gap-2">
                      <div className="min-w-0 flex-1">
                        <BudgetBar budget={budget} />
                      </div>
                      <IconButton
                        label={`Edit ${budget.category_name} budget`}
                        onClick={() => setEditing(budget)}
                      >
                        <Pencil size={16} aria-hidden />
                      </IconButton>
                      <IconButton
                        label={`Remove ${budget.category_name} budget`}
                        disabled={remove.isPending}
                        onClick={() => {
                          if (window.confirm(`Remove the ${budget.category_name} budget?`))
                            remove.mutate(budget.id)
                        }}
                      >
                        <Trash2 size={16} aria-hidden />
                      </IconButton>
                    </li>
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Card>

        <div className="flex flex-col gap-6">
          {budgets.data && budgets.data.length > 0 && (
            <Totals budgets={budgets.data} currency={currency} />
          )}
          <Card title="Add a budget">
            <NewBudget month={month} currency={currency} budgets={budgets.data ?? []} />
          </Card>
        </div>
      </div>

      {editing && (
        <Modal title={`${editing.category_name} budget`} onClose={() => setEditing(null)}>
          <EditBudget budget={editing} onDone={() => setEditing(null)} />
        </Modal>
      )}
    </>
  )
}

function Totals({ budgets, currency }: { budgets: Budget[]; currency: Currency }) {
  const sum = (key: 'spent_minor' | 'limit_minor' | 'remaining_minor') =>
    budgets.reduce((total, budget) => total + budget[key], 0)
  return (
    <Card>
      <h2 className="text-muted text-sm">Left to spend</h2>
      <p className="text-[32px] leading-tight font-semibold tracking-tight">
        <Amount minor={sum('remaining_minor')} currency={currency} />
      </p>
      <p className="text-muted mt-2 text-sm">
        <Amount minor={sum('spent_minor')} currency={currency} /> spent of{' '}
        <Amount minor={sum('limit_minor')} currency={currency} />
      </p>
    </Card>
  )
}

function NewBudget({
  month,
  currency,
  budgets,
}: {
  month: string
  currency: Currency
  budgets: Budget[]
}) {
  const categories = useCategories()
  const [categoryId, setCategoryId] = useState('')
  const [limit, setLimit] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const save = useSave((body: object) => api.post('/budgets', body), {
    onSuccess: () => {
      setCategoryId('')
      setLimit('')
    },
  })
  const taken = new Set(budgets.map((budget) => budget.category_id))
  const free = categories.data?.filter((c) => c.kind === 'expense' && !taken.has(c.id)) ?? []

  function submit(event: FormEvent) {
    event.preventDefault()
    const minor = positive(limit)
    setProblem(minor ? null : AMOUNT_HINT)
    if (minor) {
      save.mutate({ category_id: Number(categoryId), month, currency, limit_minor: minor })
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Field label="Category">
        <Select required value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
          <option value="">Choose a category</option>
          {free.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Monthly limit">
        <Input
          required
          inputMode="decimal"
          placeholder="5.000,00"
          value={limit}
          onChange={(e) => setLimit(e.target.value)}
        />
      </Field>
      <ErrorNote error={problem ?? save.error} />
      <Button type="submit" disabled={save.isPending}>
        Add budget
      </Button>
    </form>
  )
}

function EditBudget({ budget, onDone }: { budget: Budget; onDone: () => void }) {
  const [limit, setLimit] = useState(toInput(budget.limit_minor))
  const [problem, setProblem] = useState<string | null>(null)
  const save = useSave((body: object) => api.patch(`/budgets/${budget.id}`, body), {
    onSuccess: onDone,
  })
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault()
        const minor = positive(limit)
        setProblem(minor ? null : AMOUNT_HINT)
        if (minor) save.mutate({ limit_minor: minor })
      }}
    >
      <Field label="Monthly limit">
        <Input inputMode="decimal" value={limit} onChange={(e) => setLimit(e.target.value)} />
      </Field>
      <ErrorNote error={problem ?? save.error} />
      <Button type="submit" disabled={save.isPending}>
        Save
      </Button>
    </form>
  )
}
