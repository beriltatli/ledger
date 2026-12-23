import { describe, expect, it } from 'vitest'
import type { Entry, Transaction } from '../api/types'
import { accounts } from '../test/fixtures'
import {
  emptyDraft,
  fromTransaction,
  kindOf,
  newLine,
  toInputPayload,
  validate,
  withDefaults,
  type Draft,
} from './transactionDraft'

const BANK = 1
const CARD = 2
const INCOME = 3
const EXPENSES = 4
const EQUITY = 5

const draft = (part: Partial<Draft>): Draft => ({
  ...emptyDraft('2026-01-05'),
  description: 'Test',
  accountId: BANK,
  ...part,
})
const line = (accountId: number, amount: string, categoryId: number | null = null) => ({
  ...newLine(accountId),
  amount,
  categoryId,
})
const entry = (account_id: number, debit: number, credit: number): Entry => ({
  id: account_id,
  account_id,
  account_name: '',
  category_id: null,
  category_name: null,
  debit_minor: debit,
  credit_minor: credit,
})
const transaction = (...entries: Entry[]): Transaction => ({
  id: 1,
  date: '2026-01-05',
  description: 'Test',
  currency: 'TRY',
  amount_minor: 0,
  recurring_rule_id: null,
  entries,
})

describe('posting', () => {
  it('debits every split of an expense and credits the total', () => {
    const lines = [line(EXPENSES, '70,00', 10), line(EXPENSES, '30,50', 11)]
    expect(toInputPayload(draft({ lines })).entries).toEqual([
      { account_id: EXPENSES, category_id: 10, debit_minor: 7000 },
      { account_id: EXPENSES, category_id: 11, debit_minor: 3050 },
      { account_id: BANK, credit_minor: 10050 },
    ])
  })

  it('credits income and debits the receiving account', () => {
    const { entries } = toInputPayload(draft({ kind: 'income', lines: [line(INCOME, '5')] }))
    expect(entries).toEqual([
      { account_id: BANK, debit_minor: 500 },
      { account_id: INCOME, category_id: null, credit_minor: 500 },
    ])
  })

  it('moves a transfer from one account to the other', () => {
    const { entries } = toInputPayload(
      draft({ kind: 'transfer', toAccountId: CARD, lines: [{ ...newLine(), amount: '5' }] }),
    )
    expect(entries).toEqual([
      { account_id: CARD, debit_minor: 500 },
      { account_id: BANK, credit_minor: 500 },
    ])
  })
})

describe('validate', () => {
  const journal = (debit: string, credit: string) =>
    draft({
      kind: 'journal',
      journal: [
        { key: 1, accountId: BANK, categoryId: null, debit, credit: '' },
        { key: 2, accountId: EQUITY, categoryId: null, debit: '', credit },
      ],
    })

  it.each([
    [draft({ description: ' ' }), 'description'],
    [draft({ accountId: null }), 'Choose an account'],
    [draft({ lines: [line(EXPENSES, '1,2,3')] }), 'Enter an amount'],
    [draft({ lines: [line(EXPENSES, '-5')] }), 'Enter an amount'],
    [draft({ kind: 'transfer', toAccountId: BANK }), 'different accounts'],
    [journal('5', '4'), 'must be equal'],
    [journal('5', ''), 'one amount'],
  ])('explains the problem', (value, message) => expect(validate(value)).toContain(message))

  it('accepts balanced entries', () => {
    expect(validate(journal('5', '5,00'))).toBeNull()
    expect(validate(draft({ lines: [line(EXPENSES, '5')] }))).toBeNull()
  })
})

describe('reading an existing transaction', () => {
  it.each([
    ['expense', transaction(entry(EXPENSES, 5, 0), entry(CARD, 0, 5))],
    ['income', transaction(entry(BANK, 5, 0), entry(INCOME, 0, 5))],
    ['transfer', transaction(entry(CARD, 5, 0), entry(BANK, 0, 5))],
    ['journal', transaction(entry(BANK, 5, 0), entry(EQUITY, 0, 5))],
    ['journal', transaction(entry(EXPENSES, 5, 0), entry(CARD, 0, 2), entry(BANK, 0, 3))],
  ])('recognises %s', (kind, value) => expect(kindOf(value, accounts)).toBe(kind))

  it('round-trips without changing the entries', () => {
    const original = transaction(
      entry(EXPENSES, 7000, 0),
      entry(EXPENSES, 3050, 0),
      entry(BANK, 0, 10050),
    )
    const amounts = toInputPayload(fromTransaction(original, accounts)).entries.map((item) => [
      item.account_id,
      item.debit_minor ?? 0,
      item.credit_minor ?? 0,
    ])
    expect(amounts).toEqual([
      [EXPENSES, 7000, 0],
      [EXPENSES, 3050, 0],
      [BANK, 0, 10050],
    ])
  })
})

it('picks a counter account in the same currency', () => {
  const dollars = [
    { ...accounts[0], id: 20, currency: 'USD' as const },
    { ...accounts[3], id: 21, currency: 'USD' as const },
  ]
  const pick = (accountId: number) =>
    withDefaults(draft({ accountId, lines: [newLine()] }), [...accounts, ...dollars]).lines[0]
      .accountId
  expect(pick(BANK)).toBe(EXPENSES)
  expect(pick(20)).toBe(21)
})
