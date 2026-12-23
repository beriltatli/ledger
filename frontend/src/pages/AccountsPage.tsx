import { Pencil, Plus } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import { useAccounts, useSave } from '../api/hooks'
import type { Account, AccountType } from '../api/types'
import { Amount } from '../components/Amount'
import {
  Button,
  Card,
  ErrorNote,
  Field,
  IconButton,
  Input,
  Loaded,
  Modal,
  PageHeader,
  Select,
} from '../components/ui'
import { today } from '../lib/dates'
import { CURRENCIES, parseMoney } from '../lib/money'

const GROUPS: { type: AccountType; title: string; option: string }[] = [
  { type: 'asset', title: 'Assets', option: 'Asset: cash, bank, savings' },
  { type: 'liability', title: 'Liabilities', option: 'Liability: credit card, loan' },
  { type: 'income', title: 'Income', option: 'Income: where money comes from' },
  { type: 'expense', title: 'Expenses', option: 'Expense: where money goes' },
  { type: 'equity', title: 'Equity', option: 'Equity: opening balances' },
]

export function AccountsPage() {
  const accounts = useAccounts()
  const [editing, setEditing] = useState<Account | 'new' | null>(null)
  const [showArchived, setShowArchived] = useState(false)

  return (
    <>
      <PageHeader title="Accounts" subtitle="Every balance is the sum of its entries.">
        <label className="mr-2 flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="accent-accent size-4"
            checked={showArchived}
            onChange={(event) => setShowArchived(event.target.checked)}
          />
          Show archived
        </label>
        <Button onClick={() => setEditing('new')}>
          <Plus size={16} aria-hidden /> Add account
        </Button>
      </PageHeader>

      <Loaded query={accounts} height={500}>
        {(items) => (
          <div className="grid items-start gap-6 lg:grid-cols-2">
            {GROUPS.map(({ type, title }) => {
              const group = items.filter((a) => a.type === type && (showArchived || !a.is_archived))
              if (group.length === 0) return null
              return (
                <Card key={type} title={title}>
                  <ul>
                    {group.map((account) => (
                      <li
                        key={account.id}
                        className="border-rule flex items-center gap-3 border-t py-2 first:border-t-0"
                      >
                        <Link
                          to={`/transactions?account_id=${account.id}`}
                          className="min-w-0 flex-1 font-medium [overflow-wrap:anywhere] hover:underline"
                        >
                          {account.name}
                          {account.is_archived && (
                            <span className="text-muted font-normal"> (archived)</span>
                          )}
                        </Link>
                        <Amount minor={account.balance_minor} currency={account.currency} />
                        <IconButton
                          label={`Edit ${account.name}`}
                          onClick={() => setEditing(account)}
                        >
                          <Pencil size={16} aria-hidden />
                        </IconButton>
                      </li>
                    ))}
                  </ul>
                </Card>
              )
            })}
          </div>
        )}
      </Loaded>

      {editing === 'new' && (
        <Modal title="Add account" onClose={() => setEditing(null)}>
          <NewAccount onDone={() => setEditing(null)} />
        </Modal>
      )}
      {editing && editing !== 'new' && (
        <Modal title="Edit account" onClose={() => setEditing(null)}>
          <EditAccount account={editing} onDone={() => setEditing(null)} />
        </Modal>
      )}
    </>
  )
}

function NewAccount({ onDone }: { onDone: () => void }) {
  const [name, setName] = useState('')
  const [type, setType] = useState<AccountType>('asset')
  const [currency, setCurrency] = useState('TRY')
  const [opening, setOpening] = useState('')
  const [openingDate, setOpeningDate] = useState(today)
  const [problem, setProblem] = useState<string | null>(null)
  const save = useSave((body: object) => api.post('/accounts', body), { onSuccess: onDone })
  const hasOpening = type === 'asset' || type === 'liability'

  function submit(event: FormEvent) {
    event.preventDefault()
    const amount = hasOpening && opening.trim() ? parseMoney(opening) : 0
    if (amount === null) return setProblem('Enter the opening balance like 1.250,00.')
    setProblem(null)
    save.mutate({
      name,
      type,
      currency,
      opening_balance_minor: amount,
      opening_date: amount ? openingDate : null,
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Field label="Name">
        <Input value={name} required maxLength={100} onChange={(e) => setName(e.target.value)} />
      </Field>
      <Field label="Type">
        <Select value={type} onChange={(e) => setType(e.target.value as AccountType)}>
          {GROUPS.map((group) => (
            <option key={group.type} value={group.type}>
              {group.option}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Currency">
        <Select value={currency} onChange={(e) => setCurrency(e.target.value)}>
          {CURRENCIES.map((code) => (
            <option key={code}>{code}</option>
          ))}
        </Select>
      </Field>
      {hasOpening && (
        <div className="grid grid-cols-2 gap-4">
          <Field label={type === 'asset' ? 'Balance now' : 'Amount owed now'}>
            <Input
              inputMode="decimal"
              placeholder="0,00"
              value={opening}
              onChange={(e) => setOpening(e.target.value)}
            />
          </Field>
          <Field label="As of">
            <Input
              type="date"
              required
              value={openingDate}
              onChange={(e) => setOpeningDate(e.target.value)}
            />
          </Field>
        </div>
      )}
      <ErrorNote error={problem ?? save.error} />
      <Button type="submit" disabled={save.isPending}>
        Add account
      </Button>
    </form>
  )
}

function EditAccount({ account, onDone }: { account: Account; onDone: () => void }) {
  const [name, setName] = useState(account.name)
  const path = `/accounts/${account.id}`
  const save = useSave((body: object) => api.patch(path, body), { onSuccess: onDone })
  const remove = useSave(() => api.delete(path), { onSuccess: onDone })
  const busy = save.isPending || remove.isPending

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        save.mutate({ name })
      }}
      className="flex flex-col gap-4"
    >
      <Field label="Name">
        <Input value={name} required maxLength={100} onChange={(e) => setName(e.target.value)} />
      </Field>
      <ErrorNote error={save.error ?? remove.error} />
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={busy}>
          Save
        </Button>
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => save.mutate({ is_archived: !account.is_archived })}
        >
          {account.is_archived ? 'Restore' : 'Archive'}
        </Button>
        <Button
          variant="danger"
          className="ml-auto"
          disabled={busy}
          onClick={() => {
            if (window.confirm(`Delete "${account.name}"?`)) remove.mutate()
          }}
        >
          Delete
        </Button>
      </div>
    </form>
  )
}
