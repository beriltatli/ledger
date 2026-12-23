import { Pause, Play, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { useAccounts, useCategories, useRecurring, useSave } from '../api/hooks'
import type { Account, Category, RecurringRule, RecurringRun } from '../api/types'
import { Amount } from '../components/Amount'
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
import { formatDate, today } from '../lib/dates'
import { parseMoney } from '../lib/money'

function summary(result: RecurringRun, rules: RecurringRule[]): string {
  const count = result.created_transaction_ids.length
  const created =
    count === 0
      ? 'Everything is up to date.'
      : `${count} ${count === 1 ? 'transaction' : 'transactions'} created.`
  const skipped = result.skipped.map(({ rule_id, reason }) => {
    const name = rules.find((rule) => rule.id === rule_id)?.description ?? 'A rule'
    return `${name} was skipped: ${reason}.`
  })
  return [created, ...skipped].join(' ')
}

export function RecurringPage() {
  const rules = useRecurring()
  const accounts = useAccounts()
  const categories = useCategories()
  const [adding, setAdding] = useState(false)
  const run = useSave(() => api.post<RecurringRun>('/recurring/run'))
  const toggle = useSave((rule: RecurringRule) =>
    api.patch(`/recurring/${rule.id}`, { is_active: !rule.is_active }),
  )
  const remove = useSave((id: number) => api.delete(`/recurring/${id}`))
  const account = (id: number) => accounts.data?.find((item) => item.id === id)

  return (
    <>
      <PageHeader title="Recurring" subtitle="Salary, rent and subscriptions that repeat.">
        <Button variant="secondary" disabled={run.isPending} onClick={() => run.mutate()}>
          <RefreshCw size={16} aria-hidden /> Create due transactions
        </Button>
        <Button onClick={() => setAdding(true)}>
          <Plus size={16} aria-hidden /> Add rule
        </Button>
      </PageHeader>
      <ErrorNote error={run.error ?? toggle.error ?? remove.error} />
      {run.data && (
        <p role="status" className="bg-accent-soft text-accent-ink rounded-control mb-6 px-4 py-3">
          {summary(run.data, rules.data ?? [])}
        </p>
      )}

      <Card>
        <Loaded query={rules} height={300}>
          {(items) =>
            items.length === 0 ? (
              <Empty>Nothing repeats yet. Add your salary or rent to post it every month.</Empty>
            ) : (
              <ul>
                {items.map((rule) => (
                  <li
                    key={rule.id}
                    className="border-rule flex flex-wrap items-center gap-x-4 gap-y-1 border-t py-3 first:border-t-0"
                  >
                    <div className="min-w-0 flex-1 basis-52">
                      <p className="font-medium [overflow-wrap:anywhere]">{rule.description}</p>
                      <p className="text-muted text-sm">
                        {account(rule.credit_account_id)?.name} →{' '}
                        {account(rule.debit_account_id)?.name}
                      </p>
                    </div>
                    <p className="text-muted w-44 text-sm">
                      {rule.frequency === 'weekly' ? 'Weekly' : 'Monthly'}
                      <br />
                      {!rule.is_active
                        ? 'Paused'
                        : rule.next_date
                          ? `Next ${formatDate(rule.next_date)}`
                          : 'Finished'}
                    </p>
                    <Amount
                      minor={rule.amount_minor}
                      currency={account(rule.debit_account_id)?.currency}
                      className="w-32 font-medium sm:text-right"
                    />
                    <span className="flex">
                      <IconButton
                        label={`${rule.is_active ? 'Pause' : 'Resume'} ${rule.description}`}
                        onClick={() => toggle.mutate(rule)}
                      >
                        {rule.is_active ? (
                          <Pause size={16} aria-hidden />
                        ) : (
                          <Play size={16} aria-hidden />
                        )}
                      </IconButton>
                      <IconButton
                        label={`Delete ${rule.description}`}
                        onClick={() => {
                          const text = `Delete "${rule.description}"? Its past transactions stay.`
                          if (window.confirm(text)) remove.mutate(rule.id)
                        }}
                      >
                        <Trash2 size={16} aria-hidden />
                      </IconButton>
                    </span>
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </Card>

      {adding && accounts.data && categories.data && (
        <Modal title="Add recurring rule" onClose={() => setAdding(false)}>
          <NewRule
            accounts={accounts.data.filter((item) => !item.is_archived)}
            categories={categories.data}
            onDone={() => setAdding(false)}
          />
        </Modal>
      )}
    </>
  )
}

function NewRule({
  accounts,
  categories,
  onDone,
}: {
  accounts: Account[]
  categories: Category[]
  onDone: () => void
}) {
  const [problem, setProblem] = useState<string | null>(null)
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const save = useSave((body: object) => api.post('/recurring', body), { onSuccess: onDone })
  const typeOf = (id: string) => accounts.find((account) => account.id === Number(id))?.type
  const kind = typeOf(to) === 'expense' ? 'expense' : typeOf(from) === 'income' ? 'income' : null

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const amount = parseMoney(String(form.get('amount')))
    if (!amount || amount < 0) return setProblem('Enter an amount such as 1.250,00.')
    setProblem(null)
    save.mutate({
      description: form.get('description'),
      frequency: form.get('frequency'),
      amount_minor: amount,
      credit_account_id: Number(from),
      debit_account_id: Number(to),
      category_id: Number(form.get('category')) || null,
      start_date: form.get('start'),
      end_date: form.get('end') || null,
    })
  }

  const options = accounts.map((account) => (
    <option key={account.id} value={account.id}>
      {account.name}
    </option>
  ))
  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Field label="Description">
        <Input name="description" required maxLength={255} />
      </Field>
      <div className="grid grid-cols-2 gap-4">
        <Field label="Amount">
          <Input name="amount" required inputMode="decimal" placeholder="1.250,00" />
        </Field>
        <Field label="Repeats">
          <Select name="frequency">
            <option value="monthly">Monthly</option>
            <option value="weekly">Weekly</option>
          </Select>
        </Field>
        <Field label="Money comes from">
          <Select required value={from} onChange={(event) => setFrom(event.target.value)}>
            <option value="">Choose an account</option>
            {options}
          </Select>
        </Field>
        <Field label="Money goes to">
          <Select required value={to} onChange={(event) => setTo(event.target.value)}>
            <option value="">Choose an account</option>
            {options}
          </Select>
        </Field>
        <Field label="Starts">
          <Input name="start" type="date" required defaultValue={today()} />
        </Field>
        <Field label="Ends (optional)">
          <Input name="end" type="date" />
        </Field>
      </div>
      {kind && (
        <Field label="Category">
          <Select name="category" key={kind}>
            <option value="">No category</option>
            {categories
              .filter((category) => category.kind === kind)
              .map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
          </Select>
        </Field>
      )}
      <ErrorNote error={problem ?? save.error} />
      <Button type="submit" disabled={save.isPending}>
        Add rule
      </Button>
    </form>
  )
}
