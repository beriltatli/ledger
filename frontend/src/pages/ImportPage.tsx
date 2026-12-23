import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { api } from '../api/client'
import { useAccounts, useCategories, useSave } from '../api/hooks'
import type {
  Account,
  Category,
  ColumnRole,
  CsvInspection,
  ImportOptions,
  ImportPreview,
  ImportResult,
  ImportRow,
} from '../api/types'
import { Amount } from '../components/Amount'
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
import { formatDate } from '../lib/dates'
import type { Currency } from '../lib/money'

const STEPS = ['Choose a file', 'Match columns', 'Review', 'Done']

type State =
  | { step: 0 }
  | { step: 1; file: File; inspection: CsvInspection; options?: ImportOptions }
  | {
      step: 2
      file: File
      inspection: CsvInspection
      options: ImportOptions
      preview: ImportPreview
    }
  | { step: 3; result: ImportResult; accountId: number }

function form(file: File, options?: ImportOptions): FormData {
  const data = new FormData()
  data.set('file', file)
  if (options) data.set('options', JSON.stringify(options))
  return data
}

export function ImportPage() {
  const [state, setState] = useState<State>({ step: 0 })
  const accounts = useAccounts()
  const categories = useCategories()

  const inspect = useSave(
    async (file: File) => ({
      file,
      inspection: await api.post<CsvInspection>('/imports/csv/inspect', form(file)),
    }),
    { onSuccess: ({ file, inspection }) => setState({ step: 1, file, inspection }) },
  )
  const preview = useSave(
    async (input: { file: File; inspection: CsvInspection; options: ImportOptions }) => ({
      ...input,
      preview: await api.post<ImportPreview>(
        '/imports/csv/preview',
        form(input.file, input.options),
      ),
    }),
    { onSuccess: (result) => setState({ step: 2, ...result }) },
  )
  const commit = useSave(
    async ({ file, options }: { file: File; options: ImportOptions }) => ({
      accountId: options.account_id,
      result: await api.post<ImportResult>('/imports/csv/commit', form(file, options)),
    }),
    { onSuccess: (result) => setState({ step: 3, ...result }) },
  )

  return (
    <>
      <PageHeader title="Import a bank statement" subtitle="Nothing is saved until you confirm." />
      <ol className="mb-6 flex flex-wrap gap-x-6 gap-y-1 text-sm">
        {STEPS.map((label, index) => (
          <li
            key={label}
            aria-current={index === state.step ? 'step' : undefined}
            className={index === state.step ? 'font-semibold' : 'text-muted'}
          >
            {label}
          </li>
        ))}
      </ol>

      <Loaded query={accounts} height={300}>
        {(accountList) => (
          <Loaded query={categories} height={300}>
            {(categoryList) => (
              <Card>
                {state.step === 0 && (
                  <UploadStep
                    busy={inspect.isPending}
                    error={inspect.error}
                    onFile={(file) => inspect.mutate(file)}
                  />
                )}
                {state.step === 1 && (
                  <MappingStep
                    inspection={state.inspection}
                    initial={state.options}
                    accounts={accountList.filter((account) => !account.is_archived)}
                    busy={preview.isPending}
                    error={preview.error}
                    onBack={() => setState({ step: 0 })}
                    onNext={(options) =>
                      preview.mutate({ file: state.file, inspection: state.inspection, options })
                    }
                  />
                )}
                {state.step === 2 && (
                  <ReviewStep
                    preview={state.preview}
                    currency={
                      accountList.find((a) => a.id === state.options.account_id)?.currency ?? 'TRY'
                    }
                    categories={categoryList}
                    busy={commit.isPending}
                    error={commit.error}
                    onBack={() => setState({ ...state, step: 1 })}
                    onCommit={(choices) =>
                      commit.mutate({
                        file: state.file,
                        options: { ...state.options, ...choices },
                      })
                    }
                  />
                )}
                {state.step === 3 && (
                  <DoneStep
                    result={state.result}
                    accountId={state.accountId}
                    onRestart={() => setState({ step: 0 })}
                  />
                )}
              </Card>
            )}
          </Loaded>
        )}
      </Loaded>
    </>
  )
}

interface StepProps {
  busy: boolean
  error: Error | null
}

function UploadStep({ busy, error, onFile }: StepProps & { onFile: (file: File) => void }) {
  return (
    <div className="flex max-w-lg flex-col gap-4">
      <Field label="CSV file" hint="Exported from your bank, up to 2 MB and 5,000 rows">
        <input
          type="file"
          accept=".csv,.txt,text/csv"
          disabled={busy}
          className="file:rounded-control file:bg-accent text-sm file:mr-4 file:h-10 file:cursor-pointer file:border-0 file:px-4 file:font-semibold file:text-white"
          onChange={(event) => {
            const file = event.target.files?.[0]
            if (file) onFile(file)
          }}
        />
      </Field>
      <ErrorNote error={error} />
    </div>
  )
}

const DELIMITERS = [
  [';', 'Semicolon ;'],
  [',', 'Comma ,'],
  ['\t', 'Tab'],
  ['|', 'Pipe |'],
]
const DATE_FORMATS = [
  ['dd.MM.yyyy', '31.12.2026'],
  ['dd/MM/yyyy', '31/12/2026'],
  ['yyyy-MM-dd', '2026-12-31'],
  ['MM/dd/yyyy', '12/31/2026'],
]

function MappingStep({
  inspection,
  initial,
  accounts,
  busy,
  error,
  onBack,
  onNext,
}: StepProps & {
  inspection: CsvInspection
  initial?: ImportOptions
  accounts: Account[]
  onBack: () => void
  onNext: (options: ImportOptions) => void
}) {
  const own = accounts.filter((account) => account.type === 'asset' || account.type === 'liability')
  const suggested = initial?.columns ?? inspection.suggested_columns
  const [columns, setColumns] = useState(suggested)
  const [isPair, setPair] = useState(suggested.money_in !== undefined)
  const [accountId, setAccountId] = useState<number | null>(
    // Never guess between accounts: a statement in the wrong one is tedious to undo.
    initial?.account_id ?? (own.length === 1 ? own[0].id : null),
  )
  const [delimiter, setDelimiter] = useState(initial?.delimiter ?? inspection.delimiter)
  const [headerRow, setHeaderRow] = useState(initial?.header_row ?? inspection.header_row)
  const [dateFormat, setDateFormat] = useState(initial?.date_format ?? 'dd.MM.yyyy')
  const [numberFormat, setNumberFormat] = useState(initial?.number_format ?? 'tr')
  const [invert, setInvert] = useState(initial?.invert_amounts ?? false)
  const [problem, setProblem] = useState<string | null>(null)

  const currency = accounts.find((account) => account.id === accountId)?.currency
  const counter = (type: 'income' | 'expense') =>
    accounts.find((account) => account.type === type && account.currency === currency)?.id
  const roles: [ColumnRole, string][] = [
    ['date', 'Date'],
    ['description', 'Description'],
    ...(isPair
      ? ([
          ['money_out', 'Money out (Borç)'],
          ['money_in', 'Money in (Alacak)'],
        ] as [ColumnRole, string][])
      : ([['amount', 'Amount']] as [ColumnRole, string][])),
  ]

  function submit(event: FormEvent) {
    event.preventDefault()
    const income = counter('income')
    const expense = counter('expense')
    if (!accountId || !income || !expense)
      return setProblem(`You need an income and an expense account in ${currency ?? 'TRY'} first.`)
    if (roles.some(([role]) => columns[role] === undefined))
      return setProblem('Choose a column for every field.')
    setProblem(null)
    onNext({
      account_id: accountId,
      income_account_id: income,
      expense_account_id: expense,
      columns: Object.fromEntries(roles.map(([role]) => [role, columns[role]])),
      delimiter,
      header_row: headerRow,
      date_format: dateFormat,
      number_format: numberFormat,
      invert_amounts: invert,
      row_categories: {},
      excluded_rows: [],
      include_duplicates: false,
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-6">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <caption className="text-muted mb-2 text-left">First rows of your file</caption>
          <thead>
            <tr>
              {inspection.columns.map((name, index) => (
                <th key={index} className="py-2 pr-6 text-left font-semibold whitespace-nowrap">
                  {name || `Column ${index + 1}`}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {inspection.sample_rows.map((row, index) => (
              <tr key={index} className="border-rule border-t">
                {row.map((cell, column) => (
                  <td key={column} className="py-2 pr-6 whitespace-nowrap">
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Field label="Import into">
          <Select
            required
            value={accountId ?? ''}
            onChange={(e) => setAccountId(Number(e.target.value) || null)}
          >
            <option value="">Choose an account</option>
            {own.map((account) => (
              <option key={account.id} value={account.id}>
                {account.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Amounts are in">
          <Select
            value={isPair ? 'pair' : 'single'}
            onChange={(e) => setPair(e.target.value === 'pair')}
          >
            <option value="single">One column with a sign</option>
            <option value="pair">Two columns, in and out</option>
          </Select>
        </Field>
        {roles.map(([role, label]) => (
          <Field key={role} label={label}>
            <Select
              value={columns[role] ?? ''}
              onChange={(e) =>
                setColumns({
                  ...columns,
                  [role]: e.target.value === '' ? undefined : Number(e.target.value),
                })
              }
            >
              <option value="">Choose a column</option>
              {inspection.columns.map((name, index) => (
                <option key={index} value={index}>
                  {name || `Column ${index + 1}`}
                </option>
              ))}
            </Select>
          </Field>
        ))}
        <Field label="Dates look like">
          <Select value={dateFormat} onChange={(e) => setDateFormat(e.target.value)}>
            {DATE_FORMATS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Numbers look like">
          <Select
            value={numberFormat}
            onChange={(e) => setNumberFormat(e.target.value as 'tr' | 'en')}
          >
            <option value="tr">1.234,56</option>
            <option value="en">1,234.56</option>
          </Select>
        </Field>
      </div>

      <details className="text-sm">
        <summary className="text-muted cursor-pointer font-medium">More options</summary>
        <div className="mt-4 grid items-end gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Separator">
            <Select value={delimiter} onChange={(e) => setDelimiter(e.target.value)}>
              {DELIMITERS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Column names are on row">
            <Input
              type="number"
              min={1}
              required
              value={headerRow + 1}
              onChange={(e) => setHeaderRow(Math.max(0, Number(e.target.value) - 1))}
            />
          </Field>
          <label className="flex h-10 items-center gap-2 sm:col-span-2">
            <input
              type="checkbox"
              className="accent-accent size-4"
              checked={invert}
              onChange={(e) => setInvert(e.target.checked)}
            />
            Purchases are listed as positive amounts (card statements)
          </label>
        </div>
      </details>

      <ErrorNote error={problem ?? error} />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onBack}>
          Choose another file
        </Button>
        <Button type="submit" disabled={busy}>
          Preview import
        </Button>
      </div>
    </form>
  )
}

type Choices = Pick<ImportOptions, 'row_categories' | 'excluded_rows' | 'include_duplicates'>

function ReviewStep({
  preview,
  currency,
  categories,
  busy,
  error,
  onBack,
  onCommit,
}: StepProps & {
  preview: ImportPreview
  currency: Currency
  categories: Category[]
  onBack: () => void
  onCommit: (choices: Choices) => void
}) {
  const importable = (row: ImportRow) => row.status === 'ready' || row.status === 'duplicate'
  const [selected, setSelected] = useState(
    () => new Set(preview.rows.filter((row) => row.status === 'ready').map((row) => row.row)),
  )
  const [chosen, setChosen] = useState<Record<number, number>>({})
  const { duplicate, error: invalid } = preview.counts

  function toggle(row: number) {
    const next = new Set(selected)
    if (!next.delete(row)) next.add(row)
    setSelected(next)
  }

  return (
    <div className="flex flex-col gap-5">
      <p>
        {preview.rows.length} rows found.{' '}
        {duplicate > 0 && `${duplicate} already in this account, left unticked. `}
        {invalid > 0 && `${invalid} could not be read and will be skipped.`}
      </p>
      {preview.rows.length === 0 ? (
        <Empty>The file has no rows.</Empty>
      ) : (
        <div className="max-h-[60dvh] overflow-auto">
          <table className="w-full text-sm">
            <thead className="bg-surface text-muted sticky top-0 text-left">
              <tr>
                <th className="w-10 pb-2">
                  <span className="sr-only">Import</span>
                </th>
                <th className="pr-3 pb-2 font-medium">Date</th>
                <th className="pr-3 pb-2 font-medium">Description</th>
                <th className="pr-3 pb-2 font-medium">Category</th>
                <th className="pb-2 text-right font-medium">Amount</th>
              </tr>
            </thead>
            <tbody>
              {preview.rows.map((row) => {
                const kind = (row.amount_minor ?? 0) > 0 ? 'income' : 'expense'
                return (
                  <tr key={row.row} className="border-rule border-t">
                    <td className="py-2">
                      <input
                        type="checkbox"
                        aria-label={`Import row ${row.row}`}
                        className="accent-accent size-4"
                        disabled={!importable(row)}
                        checked={selected.has(row.row)}
                        onChange={() => toggle(row.row)}
                      />
                    </td>
                    <td className="text-muted py-2 pr-3 whitespace-nowrap">
                      {row.date ? formatDate(row.date) : `Row ${row.row}`}
                    </td>
                    <td className="py-2 pr-3 [overflow-wrap:anywhere]">
                      {row.description}
                      {row.message && (
                        <span
                          className={`block text-[13px] ${row.status === 'error' ? 'text-negative' : 'text-warning'}`}
                        >
                          {row.message}
                        </span>
                      )}
                    </td>
                    <td className="py-1 pr-3">
                      {importable(row) && (
                        <Select
                          aria-label={`Category for row ${row.row}`}
                          className="!h-9 !w-40"
                          disabled={!selected.has(row.row)}
                          value={chosen[row.row] ?? ''}
                          onChange={(event) => {
                            const next = { ...chosen }
                            if (event.target.value) next[row.row] = Number(event.target.value)
                            else delete next[row.row]
                            setChosen(next)
                          }}
                        >
                          <option value="">No category</option>
                          {categories
                            .filter((category) => category.kind === kind)
                            .map((category) => (
                              <option key={category.id} value={category.id}>
                                {category.name}
                              </option>
                            ))}
                        </Select>
                      )}
                    </td>
                    <td className="py-2 text-right font-medium">
                      {row.amount_minor !== null && (
                        <Amount minor={row.amount_minor} currency={currency} income />
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      <ErrorNote error={error} />
      <div className="flex justify-end gap-2">
        <Button variant="secondary" onClick={onBack}>
          Back
        </Button>
        <Button
          disabled={busy || selected.size === 0}
          onClick={() =>
            onCommit({
              row_categories: chosen,
              // Unticked rows are excluded by number, so a ticked duplicate is imported on purpose.
              excluded_rows: preview.rows
                .filter((row) => importable(row) && !selected.has(row.row))
                .map((row) => row.row),
              include_duplicates: true,
            })
          }
        >
          Import {selected.size} {selected.size === 1 ? 'transaction' : 'transactions'}
        </Button>
      </div>
    </div>
  )
}

function DoneStep({
  result,
  accountId,
  onRestart,
}: {
  result: ImportResult
  accountId: number
  onRestart: () => void
}) {
  return (
    <Empty
      action={
        <div className="flex flex-wrap justify-center gap-2">
          <Button variant="secondary" onClick={onRestart}>
            Import another file
          </Button>
          <Link
            to={`/transactions?account_id=${accountId}`}
            className="bg-accent hover:bg-accent-dark rounded-control inline-flex h-10 items-center px-4 text-sm font-semibold text-white"
          >
            View transactions
          </Link>
        </div>
      }
    >
      {result.imported} {result.imported === 1 ? 'transaction' : 'transactions'} imported.
    </Empty>
  )
}
