import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type UseMutationOptions,
} from '@tanstack/react-query'
import type { Currency } from '../lib/money'
import { api, type Params } from './client'
import type {
  Account,
  Budget,
  Category,
  MonthlyFlow,
  NetWorthPoint,
  Page,
  RecurringRule,
  SpendingReport,
  Transaction,
} from './types'

const ALL = { page_size: 200 }

export const useAccounts = () =>
  useQuery({
    queryKey: ['accounts'],
    queryFn: () => api.get<Page<Account>>('/accounts', { ...ALL, include_archived: true }),
    select: (page) => page.items,
  })

export const useCategories = () =>
  useQuery({
    queryKey: ['categories'],
    queryFn: () => api.get<Page<Category>>('/categories', ALL),
    select: (page) => page.items,
  })

export const useTransactions = (params: Params) =>
  useQuery({
    queryKey: ['transactions', params],
    queryFn: () => api.get<Page<Transaction>>('/transactions', params),
    placeholderData: keepPreviousData,
  })

export const useBudgets = (month: string, currency?: Currency) =>
  useQuery({
    queryKey: ['budgets', month, currency],
    queryFn: () => api.get<Page<Budget>>('/budgets', { ...ALL, month, currency }),
    select: (page) => page.items,
  })

export const useRecurring = () =>
  useQuery({
    queryKey: ['recurring'],
    queryFn: () => api.get<Page<RecurringRule>>('/recurring', ALL),
    select: (page) => page.items,
  })

export interface Period extends Params {
  date_from: string
  date_to: string
  currency: Currency
}

const useReport = <T>(name: string, period: Period) =>
  useQuery({
    queryKey: ['reports', name, period],
    queryFn: () => api.get<T>(`/reports/${name}`, period),
    placeholderData: keepPreviousData,
  })

export const useIncomeExpense = (period: Period) =>
  useReport<{ months: MonthlyFlow[] }>('income-expense', period)
export const useSpending = (period: Period) =>
  useReport<SpendingReport>('spending-by-category', period)
export const useNetWorth = (period: Period) =>
  useReport<{ points: NetWorthPoint[] }>('net-worth', period)

/** Any write can move balances, budgets and reports, so every query is refreshed. */
export function useSave<TInput = void, TResult = unknown>(
  mutationFn: (input: TInput) => Promise<TResult>,
  options: Pick<UseMutationOptions<TResult, Error, TInput>, 'onSuccess'> = {},
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    ...options,
    onSettled: () => client.invalidateQueries(),
  })
}
