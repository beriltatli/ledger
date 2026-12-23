import { Plus, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { api } from '../api/client'
import { useSave } from '../api/hooks'
import type { Account, Category, Transaction } from '../api/types'
import { today } from '../lib/dates'
import type { Currency } from '../lib/money'
import {
  emptyDraft,
  fromTransaction,
  newJournalLine,
  newLine,
  toEntries,
  toInputPayload,
  toJournal,
  totals,
  validate,
  withDefaults,
  type Draft,
  type DraftKind,
  type DraftLine,
  type JournalLine,
} from '../lib/transactionDraft'
import { Amount } from './Amount'
import { Button, ErrorNote, Field, IconButton, Input, Select } from './ui'

const KINDS: { value: DraftKind; label: string }[] = [
  { value: 'expense', label: 'Expense' },
  { value: 'income', label: 'Income' },
  { value: 'transfer', label: 'Transfer' },
  { value: 'journal', label: 'Journal' },
]
const ACCOUNT_LABEL = { expense: 'Paid from', income: 'Received into', transfer: 'From' }

interface Props {
  accounts: Account[]
  categories: Category[]
  /** Edit this transaction instead of creating one. */
  transaction?: Transaction
  onDone: () => void
}

export function TransactionForm({ accounts, categories, transaction, onDone }: Props) {
  const [stored, setDraft] = useState<Draft>(() =>
    transaction ? fromTransaction(transaction, accounts) : emptyDraft(today()),
  )
  const [showProblem, setShowProblem] = useState(false)
  const draft = withDefaults(stored, accounts)
  const change = (part: Partial<Draft>) => setDraft({ ...draft, ...part })

  const save = useSave(
    () =>
      transaction
        ? api.put(`/transactions/${transaction.id}`, toInputPayload(draft))
        : api.post('/transactions', toInputPayload(draft)),
    { onSuccess: onDone },
  )
  const remove = useSave(() => api.delete(`/transactions/${transaction?.id}`), {
    onSuccess: onDone,
  })

  const problem = validate(draft)
  const used = new Set(transaction?.entries.map((entry) => entry.account_id))
  const usable = accounts.filter((account) => !account.is_archived || used.has(account.id))
  const own = usable.filter((account) => account.type === 'asset' || account.type === 'liability')
  const entries = toEntries(draft)
  const firstAccount = draft.kind === 'journal' ? draft.journal[0]?.accountId : draft.accountId
  const currency = accounts.find((account) => account.id === firstAccount)?.currency ?? 'TRY'

  function switchKind(kind: DraftKind) {
    if (kind === draft.kind) return
    const isBlank = totals(entries).debit === 0
    change({
      kind,
      // Moving to the journal shows the entries the friendly form was about to post.
      ...(kind === 'journal' && !isBlank ? { journal: toJournal(entries) } : {}),
      // Income and expense categories do not mix; a transfer has a single amount.
      lines: draft.lines
        .slice(0, kind === 'transfer' ? 1 : undefined)
        .map((line) => ({ ...line, categoryId: null })),
    })
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    setShowProblem(true)
    if (!problem) save.mutate()
  }

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-5">
      <fieldset className="bg-ground rounded-control flex gap-1 p-1">
        <legend className="sr-only">Type</legend>
        {KINDS.map(({ value, label }) => (
          <label
            key={value}
            className="has-checked:bg-surface text-muted has-checked:text-ink has-focus-visible:outline-accent flex-1 cursor-pointer rounded-lg py-1.5 text-center text-sm font-medium has-checked:font-semibold has-focus-visible:outline-2"
          >
            <input
              type="radio"
              name="kind"
              className="sr-only"
              checked={draft.kind === value}
              onChange={() => switchKind(value)}
            />
            {label}
          </label>
        ))}
      </fieldset>

      <div className="grid gap-4 sm:grid-cols-[10.5rem_1fr]">
        <Field label="Date">
          <Input
            type="date"
            value={draft.date}
            onChange={(event) => change({ date: event.target.value })}
          />
        </Field>
        <Field label="Description">
          <Input
            value={draft.description}
            maxLength={255}
            onChange={(event) => change({ description: event.target.value })}
          />
        </Field>
      </div>

      {draft.kind === 'journal' ? (
        <JournalLines
          lines={draft.journal}
          accounts={usable}
          categories={categories}
          onChange={(journal) => change({ journal })}
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={ACCOUNT_LABEL[draft.kind]}>
              <AccountSelect
                accounts={own}
                value={draft.accountId}
                onChange={(accountId) => change({ accountId })}
              />
            </Field>
            {draft.kind === 'transfer' && (
              <Field label="To">
                <AccountSelect
                  accounts={own}
                  value={draft.toAccountId}
                  onChange={(toAccountId) => change({ toAccountId })}
                />
              </Field>
            )}
          </div>
          <SplitLines
            kind={draft.kind}
            lines={draft.lines}
            accounts={usable.filter((a) => a.type === draft.kind && a.currency === currency)}
            categories={categories.filter((category) => category.kind === draft.kind)}
            onChange={(lines) => change({ lines })}
          />
        </>
      )}

      <BalanceStrip {...totals(entries)} currency={currency} />
      {showProblem && <ErrorNote error={problem} />}
      <ErrorNote error={save.error ?? remove.error} />

      <div className="flex items-center justify-between gap-2">
        {transaction ? (
          <Button
            variant="danger"
            disabled={remove.isPending}
            onClick={() => {
              if (window.confirm(`Delete "${transaction.description}"?`)) remove.mutate()
            }}
          >
            Delete
          </Button>
        ) : (
          <span />
        )}
        <div className="flex gap-2">
          <Button variant="secondary" onClick={onDone}>
            Cancel
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? 'Saving…' : transaction ? 'Save changes' : 'Add transaction'}
          </Button>
        </div>
      </div>
    </form>
  )
}

/** The double-entry rule, visible while typing. */
function BalanceStrip({
  debit,
  credit,
  difference,
  currency,
}: {
  debit: number
  credit: number
  difference: number
  currency: Currency
}) {
  const balanced = difference === 0
  return (
    <div
      aria-live="polite"
      className={`rounded-control flex flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 py-3 text-sm ${
        balanced ? 'bg-raised' : 'bg-warning-soft text-warning'
      }`}
    >
      <span>
        Debits <Amount minor={debit} currency={currency} className="font-semibold" />
      </span>
      <span>
        Credits <Amount minor={credit} currency={currency} className="font-semibold" />
      </span>
      <span className="font-semibold">
        {balanced ? (
          'Balanced'
        ) : (
          <>
            Out by <Amount minor={Math.abs(difference)} currency={currency} />
          </>
        )}
      </span>
    </div>
  )
}

interface SelectProps<T> {
  value: number | null
  onChange: (id: number | null) => void
  id?: string
  'aria-label'?: string
  items?: T[]
}

const toId = (value: string) => (value ? Number(value) : null)

function AccountSelect({
  accounts,
  value,
  onChange,
  ...props
}: SelectProps<Account> & { accounts: Account[] }) {
  return (
    <Select value={value ?? ''} onChange={(event) => onChange(toId(event.target.value))} {...props}>
      <option value="">Choose an account</option>
      {accounts.map((account) => (
        <option key={account.id} value={account.id}>
          {account.name}
          {account.currency !== 'TRY' && ` (${account.currency})`}
        </option>
      ))}
    </Select>
  )
}

function CategorySelect({
  categories,
  value,
  onChange,
  ...props
}: SelectProps<Category> & { categories: Category[] }) {
  return (
    <Select value={value ?? ''} onChange={(event) => onChange(toId(event.target.value))} {...props}>
      <option value="">No category</option>
      {categories.map((category) => (
        <option key={category.id} value={category.id}>
          {category.name}
        </option>
      ))}
    </Select>
  )
}

function SplitLines({
  kind,
  lines,
  accounts,
  categories,
  onChange,
}: {
  kind: DraftKind
  lines: DraftLine[]
  accounts: Account[]
  categories: Category[]
  onChange: (lines: DraftLine[]) => void
}) {
  const update = (key: number, part: Partial<DraftLine>) =>
    onChange(lines.map((line) => (line.key === key ? { ...line, ...part } : line)))
  const suffix = (index: number) => (lines.length > 1 ? ` ${index + 1}` : '')

  return (
    <div className="flex flex-col gap-3">
      {lines.map((line, index) => (
        <div key={line.key} className="flex flex-wrap items-end gap-3 sm:flex-nowrap">
          {kind !== 'transfer' && (
            <Field label={`Category${suffix(index)}`} className="flex-1 basis-40">
              <CategorySelect
                categories={categories}
                value={line.categoryId}
                onChange={(categoryId) => update(line.key, { categoryId })}
              />
            </Field>
          )}
          {/* Most people have one expense account; only ask when there is a choice. */}
          {accounts.length > 1 && (
            <Field label={`Account${suffix(index)}`} className="flex-1 basis-40">
              <AccountSelect
                accounts={accounts}
                value={line.accountId}
                onChange={(accountId) => update(line.key, { accountId })}
              />
            </Field>
          )}
          <Field label={`Amount${suffix(index)}`} className="flex-1 basis-32">
            <Input
              inputMode="decimal"
              placeholder="1.250,00"
              value={line.amount}
              className="tabular text-right"
              onChange={(event) => update(line.key, { amount: event.target.value })}
            />
          </Field>
          {lines.length > 1 && (
            <IconButton
              label={`Remove split ${index + 1}`}
              onClick={() => onChange(lines.filter((item) => item.key !== line.key))}
            >
              <Trash2 size={16} aria-hidden />
            </IconButton>
          )}
        </div>
      ))}
      {kind !== 'transfer' && (
        <Button
          variant="ghost"
          className="self-start"
          onClick={() => onChange([...lines, newLine(lines.at(-1)?.accountId)])}
        >
          <Plus size={16} aria-hidden /> Split across categories
        </Button>
      )}
    </div>
  )
}

function JournalLines({
  lines,
  accounts,
  categories,
  onChange,
}: {
  lines: JournalLine[]
  accounts: Account[]
  categories: Category[]
  onChange: (lines: JournalLine[]) => void
}) {
  const update = (key: number, part: Partial<JournalLine>) =>
    onChange(lines.map((line) => (line.key === key ? { ...line, ...part } : line)))
  const typeOf = (id: number | null) => accounts.find((account) => account.id === id)?.type

  return (
    <div className="flex flex-col gap-3">
      {lines.map((line, index) => {
        const type = typeOf(line.accountId)
        const name = `Entry ${index + 1}`
        return (
          <div
            key={line.key}
            className="grid grid-cols-2 items-center gap-2 sm:grid-cols-[1.3fr_1fr_7rem_7rem_2.5rem]"
          >
            <AccountSelect
              aria-label={`${name} account`}
              accounts={accounts}
              value={line.accountId}
              onChange={(accountId) => update(line.key, { accountId, categoryId: null })}
            />
            {type === 'income' || type === 'expense' ? (
              <CategorySelect
                aria-label={`${name} category`}
                categories={categories.filter((category) => category.kind === type)}
                value={line.categoryId}
                onChange={(categoryId) => update(line.key, { categoryId })}
              />
            ) : (
              <span className="text-muted px-3 text-sm">{type ? 'No category' : ''}</span>
            )}
            <Input
              aria-label={`${name} debit`}
              inputMode="decimal"
              placeholder="Debit"
              value={line.debit}
              className="tabular text-right"
              onChange={(event) => update(line.key, { debit: event.target.value })}
            />
            <Input
              aria-label={`${name} credit`}
              inputMode="decimal"
              placeholder="Credit"
              value={line.credit}
              className="tabular text-right"
              onChange={(event) => update(line.key, { credit: event.target.value })}
            />
            {lines.length > 2 && (
              <IconButton
                label={`Remove entry ${index + 1}`}
                onClick={() => onChange(lines.filter((item) => item.key !== line.key))}
              >
                <Trash2 size={16} aria-hidden />
              </IconButton>
            )}
          </div>
        )
      })}
      <Button
        variant="ghost"
        className="self-start"
        onClick={() => onChange([...lines, newJournalLine()])}
      >
        <Plus size={16} aria-hidden /> Add entry
      </Button>
    </div>
  )
}
