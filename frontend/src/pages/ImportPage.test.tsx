import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, it } from 'vitest'
import type { ImportOptions, ImportRow } from '../api/types'
import { accounts, categories, mockApi, page, renderApp } from '../test/fixtures'
import { ImportPage } from './ImportPage'

const row = (number: number, part: Partial<ImportRow>): ImportRow => ({
  row: number,
  status: 'ready',
  date: '2026-01-05',
  description: `Row ${number}`,
  amount_minor: -5000,
  category_id: null,
  message: null,
  ...part,
})

it('maps, previews and imports only the ticked rows', async () => {
  const sent: ImportOptions[] = []
  const options = (body: unknown) => JSON.parse(String((body as FormData).get('options')))
  mockApi({
    'GET /accounts': () => ({ body: page(accounts) }),
    'GET /categories': () => ({ body: page(categories) }),
    'POST /imports/csv/inspect': () => ({
      body: {
        delimiter: ';',
        header_row: 0,
        columns: ['Tarih', 'Açıklama', 'Tutar'],
        sample_rows: [['05.01.2026', 'Migros', '-50,00']],
        suggested_columns: { date: 0, description: 1, amount: 2 },
      },
    }),
    'POST /imports/csv/preview': (body) => {
      sent.push(options(body))
      return {
        body: {
          rows: [
            row(2, { description: 'Migros' }),
            row(3, { description: 'Unwanted' }),
            row(4, { status: 'duplicate', message: 'Already in this account' }),
            row(5, { status: 'error', date: null, amount_minor: null, message: 'Bad date' }),
          ],
          counts: { ready: 2, duplicate: 1, excluded: 0, error: 1 },
        },
      }
    },
    'POST /imports/csv/commit': (body) => {
      sent.push(options(body))
      return {
        body: { imported: 1, skipped_duplicates: 0, skipped_errors: 1, transaction_ids: [9] },
      }
    },
  })
  const user = userEvent.setup()
  renderApp(<ImportPage />)

  await user.upload(await screen.findByLabelText('CSV file'), new File(['x'], 'statement.csv'))
  expect(await screen.findByLabelText('Date')).toHaveDisplayValue('Tarih')
  await user.selectOptions(screen.getByLabelText('Import into'), 'Bank')
  await user.click(screen.getByRole('button', { name: 'Preview import' }))
  expect(sent[0]).toMatchObject({
    account_id: 1,
    income_account_id: 3,
    expense_account_id: 4,
    columns: { date: 0, description: 1, amount: 2 },
    number_format: 'tr',
  })

  expect(await screen.findByLabelText('Import row 4')).not.toBeChecked()
  expect(screen.getByLabelText('Import row 5')).toBeDisabled()
  await user.click(screen.getByLabelText('Import row 3'))
  await user.selectOptions(screen.getByLabelText('Category for row 2'), 'Groceries')
  await user.click(screen.getByRole('button', { name: 'Import 1 transaction' }))

  expect(await screen.findByText('1 transaction imported.')).toBeVisible()
  expect(sent[1]).toMatchObject({ excluded_rows: [3, 4], row_categories: { 2: 10 } })
})
