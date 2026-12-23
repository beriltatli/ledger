import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it, vi } from 'vitest'
import { accounts, categories, mockApi, renderApp } from '../test/fixtures'
import { TransactionForm } from './TransactionForm'

function setup(response: { status?: number; body: unknown } = { status: 201, body: {} }) {
  const sent: unknown[] = []
  const onDone = vi.fn()
  mockApi({
    'POST /transactions': (body) => {
      sent.push(JSON.parse(String(body)))
      return response
    },
  })
  renderApp(<TransactionForm accounts={accounts} categories={categories} onDone={onDone} />)
  return { sent, onDone, user: userEvent.setup() }
}

it('posts a split expense as balanced entries', async () => {
  const { sent, onDone, user } = setup()
  await user.type(screen.getByLabelText('Description'), 'Migros')
  await user.selectOptions(screen.getByLabelText('Paid from'), 'Card')
  await user.selectOptions(screen.getByLabelText('Category'), 'Groceries')
  await user.type(screen.getByLabelText('Amount'), '1.000,00')
  await user.click(screen.getByRole('button', { name: /split/i }))
  await user.selectOptions(screen.getByLabelText('Category 2'), 'Shopping')
  await user.type(screen.getByLabelText('Amount 2'), '250,50')
  expect(screen.getByText('Balanced')).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Add transaction' }))

  await waitFor(() => expect(onDone).toHaveBeenCalled())
  expect(sent).toEqual([
    expect.objectContaining({
      description: 'Migros',
      entries: [
        { account_id: 4, category_id: 10, debit_minor: 100000 },
        { account_id: 4, category_id: 11, debit_minor: 25050 },
        { account_id: 2, credit_minor: 125050 },
      ],
    }),
  ])
})

it('refuses an unbalanced journal and says by how much', async () => {
  const { sent, user } = setup()
  await user.click(screen.getByRole('radio', { name: 'Journal' }))
  await user.type(screen.getByLabelText('Description'), 'Adjustment')
  await user.selectOptions(screen.getByLabelText('Entry 1 account'), 'Bank')
  await user.type(screen.getByLabelText('Entry 1 debit'), '100')
  await user.selectOptions(screen.getByLabelText('Entry 2 account'), 'Equity')
  await user.type(screen.getByLabelText('Entry 2 credit'), '90')
  expect(screen.getByText(/Out by/)).toHaveTextContent('Out by ₺10,00')
  await user.click(screen.getByRole('button', { name: 'Add transaction' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Debits and credits must be equal.')
  expect(sent).toHaveLength(0)
})

it('only offers categories of the chosen kind', async () => {
  const { user } = setup()
  expect(screen.queryByRole('option', { name: 'Salary' })).toBeNull()
  await user.click(screen.getByRole('radio', { name: 'Income' }))
  expect(screen.getByRole('option', { name: 'Salary' })).toBeInTheDocument()
  expect(screen.queryByRole('option', { name: 'Groceries' })).toBeNull()
})

it('shows the error the server sends', async () => {
  const { onDone, user } = setup({
    status: 422,
    body: { code: 'invalid_input', detail: "Account 'Card' is archived" },
  })
  await user.type(screen.getByLabelText('Description'), 'Tea')
  await user.selectOptions(screen.getByLabelText('Paid from'), 'Card')
  await user.type(screen.getByLabelText('Amount'), '5')
  await user.click(screen.getByRole('button', { name: 'Add transaction' }))
  expect(await screen.findByRole('alert')).toHaveTextContent("Account 'Card' is archived")
  expect(onDone).not.toHaveBeenCalled()
})
