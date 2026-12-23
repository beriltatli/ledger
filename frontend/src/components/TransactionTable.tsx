import type { ReactNode } from 'react'
import type { Account, Transaction } from '../api/types'
import { formatDate } from '../lib/dates'
import { kindOf } from '../lib/transactionDraft'
import { Amount } from './Amount'
import { CategoryChip } from './CategoryChip'

/** The accounts money moved between, in reading order. */
function route(transaction: Transaction, accounts: Account[]): string {
  const names = (side: 'debit_minor' | 'credit_minor') => [
    ...new Set(transaction.entries.filter((e) => e[side] > 0).map((e) => e.account_name)),
  ]
  const kind = kindOf(transaction, accounts)
  if (kind === 'expense') return names('credit_minor').join(', ')
  if (kind === 'income') return names('debit_minor').join(', ')
  return `${names('credit_minor').join(', ')} → ${names('debit_minor').join(', ')}`
}

function Categories({ transaction }: { transaction: Transaction }) {
  const seen = new Map(
    transaction.entries
      .filter((entry) => entry.category_id !== null)
      .map((entry) => [entry.category_id, entry.category_name ?? '']),
  )
  return (
    <span className="flex flex-wrap gap-1">
      {[...seen].map(([id, name]) => (
        <CategoryChip key={id} id={id} name={name} />
      ))}
    </span>
  )
}

export function TransactionTable({
  transactions,
  accounts,
  onSelect,
  headers,
}: {
  transactions: Transaction[]
  accounts: Account[]
  onSelect: (transaction: Transaction) => void
  headers?: { date: ReactNode; description: ReactNode; amount: ReactNode }
}) {
  return (
    <table className="w-full text-sm">
      <thead className={headers ? 'text-muted text-left' : 'sr-only'}>
        <tr>
          <th className="pb-2 font-medium">{headers?.date ?? 'Date'}</th>
          <th className="pb-2 font-medium">{headers?.description ?? 'Description'}</th>
          <th className="hidden pb-2 font-medium md:table-cell">Category</th>
          <th className="hidden pb-2 font-medium md:table-cell">Account</th>
          <th className="pb-2 text-right font-medium">{headers?.amount ?? 'Amount'}</th>
        </tr>
      </thead>
      <tbody>
        {transactions.map((transaction) => (
          <tr key={transaction.id} className="border-rule hover:bg-raised border-t">
            <td className="text-muted w-28 py-3 pr-3 whitespace-nowrap">
              {formatDate(transaction.date)}
            </td>
            <td className="py-3 pr-3">
              <button
                type="button"
                onClick={() => onSelect(transaction)}
                className="text-left font-medium [overflow-wrap:anywhere] hover:underline"
              >
                {transaction.description}
              </button>
              <div className="mt-1 md:hidden">
                <Categories transaction={transaction} />
              </div>
            </td>
            <td className="hidden py-3 pr-3 md:table-cell">
              <Categories transaction={transaction} />
            </td>
            <td className="text-muted hidden py-3 pr-3 md:table-cell">
              {route(transaction, accounts)}
            </td>
            <td className="py-3 text-right font-medium">
              <Amount
                minor={transaction.amount_minor}
                currency={transaction.currency}
                income={kindOf(transaction, accounts) === 'income'}
              />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
