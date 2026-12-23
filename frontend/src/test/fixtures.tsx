import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'
import type { Account, Category } from '../api/types'

const account = (id: number, name: string, type: Account['type']): Account => ({
  id,
  name,
  type,
  currency: 'TRY',
  is_archived: false,
  balance_minor: 0,
})

export const accounts = [
  account(1, 'Bank', 'asset'),
  account(2, 'Card', 'liability'),
  account(3, 'Income', 'income'),
  account(4, 'Expenses', 'expense'),
  account(5, 'Equity', 'equity'),
]

export const categories: Category[] = [
  { id: 10, name: 'Groceries', kind: 'expense' },
  { id: 11, name: 'Shopping', kind: 'expense' },
  { id: 12, name: 'Salary', kind: 'income' },
]

export function renderApp(ui: ReactElement) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}

type Handler = (body: BodyInit | null | undefined) => { status?: number; body: unknown }

/** Replace fetch. Keys look like "POST /transactions"; query strings are ignored. */
export function mockApi(handlers: Record<string, Handler>) {
  const fetchMock = vi.fn(async (url: string, init: RequestInit = {}) => {
    const path = url.replace('/api/v1', '').split('?')[0]
    const handler = handlers[`${init.method} ${path}`]
    if (!handler) throw new Error(`Unexpected request: ${init.method} ${path}`)
    const { status = 200, body } = handler(init.body)
    return new Response(JSON.stringify(body), { status })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

export const page = <T,>(items: T[]) => ({
  items,
  total: items.length,
  page: 1,
  page_size: 200,
  pages: 1,
})
