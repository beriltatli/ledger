/**
 * The transaction form's model. People think "I paid 500 for groceries"; the API wants debits and
 * credits. A draft is the friendly shape, and these functions translate it in both directions.
 */
import type { Account, AccountType, EntryInput, Transaction, TransactionInput } from '../api/types'
import { parseMoney, toInput } from './money'

export type DraftKind = 'expense' | 'income' | 'transfer' | 'journal'

/** One split of an expense or income. */
export interface DraftLine {
  key: number
  accountId: number | null
  categoryId: number | null
  amount: string
}

/** One raw entry in journal mode. */
export interface JournalLine {
  key: number
  accountId: number | null
  categoryId: number | null
  debit: string
  credit: string
}

export interface Draft {
  kind: DraftKind
  date: string
  description: string
  /** Paid from, received into, or transferred from. */
  accountId: number | null
  toAccountId: number | null
  lines: DraftLine[]
  journal: JournalLine[]
}

let nextKey = 1
export const newLine = (accountId: number | null = null): DraftLine => ({
  key: nextKey++,
  accountId,
  categoryId: null,
  amount: '',
})
export const newJournalLine = (): JournalLine => ({
  key: nextKey++,
  accountId: null,
  categoryId: null,
  debit: '',
  credit: '',
})

export function emptyDraft(date: string): Draft {
  return {
    kind: 'expense',
    date,
    description: '',
    accountId: null,
    toAccountId: null,
    lines: [newLine()],
    journal: [newJournalLine(), newJournalLine()],
  }
}

/** Entries for the draft. Amounts that cannot be parsed count as zero. */
export function toEntries(draft: Draft): EntryInput[] {
  const amountOf = (text: string) => parseMoney(text) ?? 0
  if (draft.kind === 'journal') {
    return draft.journal.map((line) => ({
      account_id: line.accountId ?? 0,
      category_id: line.categoryId,
      debit_minor: amountOf(line.debit),
      credit_minor: amountOf(line.credit),
    }))
  }
  const total = draft.lines.reduce((sum, line) => sum + amountOf(line.amount), 0)
  const main = draft.accountId ?? 0
  if (draft.kind === 'transfer') {
    return [
      { account_id: draft.toAccountId ?? 0, debit_minor: total },
      { account_id: main, credit_minor: total },
    ]
  }
  const side = draft.kind === 'expense' ? 'debit_minor' : 'credit_minor'
  const splits = draft.lines.map((line) => ({
    account_id: line.accountId ?? 0,
    category_id: line.categoryId,
    [side]: amountOf(line.amount),
  }))
  return draft.kind === 'expense'
    ? [...splits, { account_id: main, credit_minor: total }]
    : [{ account_id: main, debit_minor: total }, ...splits]
}

export function totals(entries: EntryInput[]) {
  const debit = entries.reduce((sum, entry) => sum + (entry.debit_minor ?? 0), 0)
  const credit = entries.reduce((sum, entry) => sum + (entry.credit_minor ?? 0), 0)
  return { debit, credit, difference: debit - credit }
}

/** The first thing to fix, or null when the draft can be saved. */
export function validate(draft: Draft): string | null {
  if (!draft.date) return 'Choose a date.'
  if (!draft.description.trim()) return 'Add a description.'

  const isAmount = (text: string) => (parseMoney(text) ?? 0) > 0
  if (draft.kind === 'journal') {
    for (const line of draft.journal) {
      if (line.accountId === null) return 'Choose an account for every entry.'
      const sides = [line.debit, line.credit].filter((text) => text.trim() !== '')
      if (sides.length !== 1 || !isAmount(sides[0]))
        return 'Each entry needs one amount, such as 1.250,00, in either debit or credit.'
    }
  } else {
    if (draft.accountId === null) return 'Choose an account.'
    if (draft.kind === 'transfer') {
      if (draft.toAccountId === null) return 'Choose the account to transfer to.'
      if (draft.toAccountId === draft.accountId) return 'Choose two different accounts.'
    } else if (draft.lines.some((line) => line.accountId === null)) {
      return `Create an ${draft.kind} account in the same currency first.`
    }
    if (!draft.lines.every((line) => isAmount(line.amount)))
      return 'Enter an amount such as 1.250,00.'
  }
  return totals(toEntries(draft)).difference === 0 ? null : 'Debits and credits must be equal.'
}

export function toInputPayload(draft: Draft): TransactionInput {
  return { date: draft.date, description: draft.description.trim(), entries: toEntries(draft) }
}

const isOwn = (type: AccountType | undefined) => type === 'asset' || type === 'liability'

/** The friendly kind whose shape this transaction has, or 'journal' when it has none of them. */
export function kindOf(transaction: Transaction, accounts: Account[]): DraftKind {
  const typeOf = new Map(accounts.map((account) => [account.id, account.type]))
  const debits = transaction.entries.filter((entry) => entry.debit_minor > 0)
  const credits = transaction.entries.filter((entry) => entry.credit_minor > 0)
  const all = (entries: typeof debits, type: AccountType) =>
    entries.every((entry) => typeOf.get(entry.account_id) === type)
  const debitOwn = debits.length === 1 && isOwn(typeOf.get(debits[0].account_id))
  const creditOwn = credits.length === 1 && isOwn(typeOf.get(credits[0].account_id))
  if (creditOwn && all(debits, 'expense')) return 'expense'
  if (debitOwn && all(credits, 'income')) return 'income'
  if (debitOwn && creditOwn) return 'transfer'
  return 'journal'
}

export function toJournal(entries: EntryInput[]): JournalLine[] {
  return entries.map((entry) => ({
    key: nextKey++,
    accountId: entry.account_id || null,
    categoryId: entry.category_id ?? null,
    debit: entry.debit_minor ? toInput(entry.debit_minor) : '',
    credit: entry.credit_minor ? toInput(entry.credit_minor) : '',
  }))
}

export function fromTransaction(transaction: Transaction, accounts: Account[]): Draft {
  const kind = kindOf(transaction, accounts)
  const base = {
    ...emptyDraft(transaction.date),
    kind,
    description: transaction.description,
    journal: toJournal(transaction.entries),
  }
  if (kind === 'journal') return base
  const debits = transaction.entries.filter((entry) => entry.debit_minor > 0)
  const credits = transaction.entries.filter((entry) => entry.credit_minor > 0)
  const splits = kind === 'income' ? credits : debits
  return {
    ...base,
    accountId: (kind === 'income' ? debits : credits)[0].account_id,
    toAccountId: kind === 'transfer' ? debits[0].account_id : null,
    lines: splits.map((entry) => ({
      key: nextKey++,
      accountId: entry.account_id,
      categoryId: entry.category_id,
      amount: toInput(entry.debit_minor || entry.credit_minor),
    })),
  }
}

/**
 * Fill in what the user should not have to think about: which expense or income account a split
 * posts to. It must have the right type and the same currency as the account paid from.
 */
export function withDefaults(draft: Draft, accounts: Account[]): Draft {
  if (draft.kind !== 'expense' && draft.kind !== 'income') return draft
  const currency = accounts.find((account) => account.id === draft.accountId)?.currency ?? 'TRY'
  const options = accounts.filter((a) => a.type === draft.kind && a.currency === currency)
  const fallback = options.find((account) => !account.is_archived)?.id ?? null
  return {
    ...draft,
    lines: draft.lines.map((line) =>
      options.some((account) => account.id === line.accountId)
        ? line
        : { ...line, accountId: fallback },
    ),
  }
}
