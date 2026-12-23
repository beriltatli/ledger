import type { Currency } from '../lib/money'

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface User {
  id: number
  email: string
  full_name: string
}

export type AccountType = 'asset' | 'liability' | 'income' | 'expense' | 'equity'

export interface Account {
  id: number
  name: string
  type: AccountType
  currency: Currency
  is_archived: boolean
  balance_minor: number
}

export type CategoryKind = 'income' | 'expense'

export interface Category {
  id: number
  name: string
  kind: CategoryKind
}

export interface EntryInput {
  account_id: number
  category_id?: number | null
  debit_minor?: number
  credit_minor?: number
}

export interface TransactionInput {
  date: string
  description: string
  entries: EntryInput[]
}

export interface Entry {
  id: number
  account_id: number
  account_name: string
  category_id: number | null
  category_name: string | null
  debit_minor: number
  credit_minor: number
}

export interface Transaction {
  id: number
  date: string
  description: string
  currency: Currency
  amount_minor: number
  recurring_rule_id: number | null
  entries: Entry[]
}

export interface Budget {
  id: number
  category_id: number
  category_name: string
  month: string
  currency: Currency
  limit_minor: number
  spent_minor: number
  remaining_minor: number
  is_over_budget: boolean
}

export interface RecurringInput {
  description: string
  frequency: 'weekly' | 'monthly'
  amount_minor: number
  debit_account_id: number
  credit_account_id: number
  category_id: number | null
  start_date: string
  end_date: string | null
}

export interface RecurringRule extends RecurringInput {
  id: number
  is_active: boolean
  next_date: string | null
}

export interface RecurringRun {
  as_of: string
  created_transaction_ids: number[]
  skipped: { rule_id: number; reason: string }[]
}

export interface MonthlyFlow {
  month: string
  income_minor: number
  expense_minor: number
  net_minor: number
}

export interface SpendingReport {
  total_minor: number
  categories: { category_id: number | null; category_name: string; amount_minor: number }[]
}

export interface NetWorthPoint {
  date: string
  assets_minor: number
  liabilities_minor: number
  net_worth_minor: number
}

export interface CsvInspection {
  delimiter: string
  header_row: number
  columns: string[]
  sample_rows: string[][]
  suggested_columns: Partial<Record<ColumnRole, number>>
}

export type ColumnRole = 'date' | 'description' | 'amount' | 'money_in' | 'money_out'

export interface ImportOptions {
  account_id: number
  income_account_id: number
  expense_account_id: number
  columns: Partial<Record<ColumnRole, number>>
  delimiter: string
  header_row: number
  date_format: string
  number_format: 'tr' | 'en'
  invert_amounts: boolean
  row_categories: Record<number, number>
  excluded_rows: number[]
  include_duplicates: boolean
}

export type RowStatus = 'ready' | 'duplicate' | 'excluded' | 'error'

export interface ImportRow {
  row: number
  status: RowStatus
  date: string | null
  description: string
  amount_minor: number | null
  category_id: number | null
  message: string | null
}

export interface ImportPreview {
  rows: ImportRow[]
  counts: Record<RowStatus, number>
}

export interface ImportResult {
  imported: number
  skipped_duplicates: number
  skipped_errors: number
  transaction_ids: number[]
}
