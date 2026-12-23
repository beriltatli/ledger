import { ArrowDown, ArrowUp, Download, Plus } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { api } from '../api/client'
import { useAccounts, useCategories, useSave, useTransactions } from '../api/hooks'
import type { Transaction } from '../api/types'
import { TransactionModal } from '../components/TransactionModal'
import { TransactionTable } from '../components/TransactionTable'
import {
  Button,
  Card,
  Empty,
  ErrorNote,
  Field,
  Input,
  Loaded,
  PageHeader,
  Select,
} from '../components/ui'

const FILTERS = ['search', 'date_from', 'date_to', 'account_id', 'category_id'] as const
type Filter = (typeof FILTERS)[number]

export function TransactionsPage() {
  // Filters live in the URL, so a filtered view can be bookmarked and survives a reload.
  const [params, setParams] = useSearchParams()
  const [selected, setSelected] = useState<Transaction | 'new' | null>(null)
  const accounts = useAccounts()
  const categories = useCategories()

  const filters = Object.fromEntries(FILTERS.map((name) => [name, params.get(name) ?? '']))
  const sort = params.get('sort') ?? '-date'
  const page = Number(params.get('page') ?? 1)
  const hasFilters = FILTERS.some((name) => filters[name])
  const query = useTransactions({ ...filters, sort, page, page_size: 25 })
  const exportCsv = useSave(() =>
    api.download('/reports/transactions/export', filters, 'transactions.csv'),
  )

  function set(changes: Record<string, string>) {
    setParams(
      (previous) => {
        const next = new URLSearchParams(previous)
        next.delete('page') // any change starts again from the first page
        for (const [name, value] of Object.entries(changes)) {
          if (value) next.set(name, value)
          else next.delete(name)
        }
        return next
      },
      { replace: true },
    )
  }
  const bind = (name: Filter) => ({
    value: filters[name],
    onChange: (event: { target: { value: string } }) => set({ [name]: event.target.value }),
  })

  const sortHeader = (key: string, label: string) => {
    const active = sort.replace('-', '') === key
    const Icon = sort.startsWith('-') ? ArrowDown : ArrowUp
    return (
      <button
        type="button"
        onClick={() => set({ sort: sort === `-${key}` ? key : `-${key}` })}
        className={`inline-flex items-center gap-1 ${active ? 'text-ink font-semibold' : 'hover:text-ink'}`}
      >
        {label}
        {active && (
          <Icon size={14} aria-label={sort.startsWith('-') ? 'descending' : 'ascending'} />
        )}
      </button>
    )
  }

  return (
    <>
      <PageHeader title="Transactions">
        <Button
          variant="secondary"
          disabled={exportCsv.isPending}
          onClick={() => exportCsv.mutate()}
        >
          <Download size={16} aria-hidden /> Export CSV
        </Button>
        <Button onClick={() => setSelected('new')}>
          <Plus size={16} aria-hidden /> Add transaction
        </Button>
      </PageHeader>
      <ErrorNote error={exportCsv.error} />

      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-[1.5fr_1fr_1fr_10rem_10rem_auto] lg:items-end">
        <Field label="Search" className="col-span-2 lg:col-span-1">
          <Input type="search" placeholder="Description" {...bind('search')} />
        </Field>
        <Field label="Account">
          <Select {...bind('account_id')}>
            <option value="">All accounts</option>
            {accounts.data?.map((account) => (
              <option key={account.id} value={account.id}>
                {account.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Category">
          <Select {...bind('category_id')}>
            <option value="">All categories</option>
            {categories.data?.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="From">
          <Input type="date" {...bind('date_from')} />
        </Field>
        <Field label="To">
          <Input type="date" {...bind('date_to')} />
        </Field>
        {hasFilters && (
          <Button
            variant="ghost"
            onClick={() => set(Object.fromEntries(FILTERS.map((name) => [name, ''])))}
          >
            Clear
          </Button>
        )}
      </div>

      <Card>
        <Loaded query={query} height={600}>
          {({ items, total, pages }) =>
            items.length === 0 ? (
              <Empty>
                {hasFilters
                  ? 'No transactions match these filters.'
                  : 'No transactions yet. Add one, or import a bank statement.'}
              </Empty>
            ) : (
              <>
                <TransactionTable
                  transactions={items}
                  accounts={accounts.data ?? []}
                  onSelect={setSelected}
                  headers={{
                    date: sortHeader('date', 'Date'),
                    description: sortHeader('description', 'Description'),
                    amount: sortHeader('amount', 'Amount'),
                  }}
                />
                <footer className="border-rule mt-2 flex items-center justify-between gap-4 border-t pt-4 text-sm">
                  <span className="text-muted">
                    {total} {total === 1 ? 'transaction' : 'transactions'}, page {page} of {pages}
                  </span>
                  <span className="flex gap-2">
                    <Button
                      variant="secondary"
                      disabled={page <= 1}
                      onClick={() => set({ page: String(page - 1) })}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={page >= pages}
                      onClick={() => set({ page: String(page + 1) })}
                    >
                      Next
                    </Button>
                  </span>
                </footer>
              </>
            )
          }
        </Loaded>
      </Card>

      {selected && (
        <TransactionModal
          transaction={selected === 'new' ? undefined : selected}
          onClose={() => setSelected(null)}
        />
      )}
    </>
  )
}
