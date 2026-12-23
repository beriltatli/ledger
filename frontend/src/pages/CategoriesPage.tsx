import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { api } from '../api/client'
import { useCategories, useSave } from '../api/hooks'
import type { Category, CategoryKind } from '../api/types'
import {
  Button,
  Card,
  Empty,
  ErrorNote,
  IconButton,
  Input,
  Loaded,
  PageHeader,
} from '../components/ui'

export function CategoriesPage() {
  const categories = useCategories()
  return (
    <>
      <PageHeader
        title="Categories"
        subtitle="Labels for income and expenses. Budgets and reports are built on them."
      />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        {(['expense', 'income'] as const).map((kind) => (
          <Card key={kind} title={kind === 'expense' ? 'Expense categories' : 'Income categories'}>
            <Loaded query={categories} height={300}>
              {(items) => (
                <CategoryList kind={kind} items={items.filter((item) => item.kind === kind)} />
              )}
            </Loaded>
          </Card>
        ))}
      </div>
    </>
  )
}

function CategoryList({ kind, items }: { kind: CategoryKind; items: Category[] }) {
  const [name, setName] = useState('')
  const create = useSave(() => api.post('/categories', { name, kind }), {
    onSuccess: () => setName(''),
  })
  const rename = useSave((change: { id: number; name: string }) =>
    api.patch(`/categories/${change.id}`, { name: change.name }),
  )
  const remove = useSave((id: number) => api.delete(`/categories/${id}`))

  return (
    <>
      <form
        className="mb-4 flex gap-2"
        onSubmit={(event) => {
          event.preventDefault()
          create.mutate()
        }}
      >
        <Input
          aria-label={`New ${kind} category`}
          placeholder="New category"
          required
          maxLength={60}
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
        <Button type="submit" variant="secondary" disabled={create.isPending}>
          Add
        </Button>
      </form>
      <ErrorNote error={create.error ?? rename.error ?? remove.error} />
      {items.length === 0 && <Empty>No {kind} categories yet.</Empty>}
      <ul>
        {items.map((item) => (
          <li key={item.id} className="flex items-center gap-2 py-0.5">
            {/* Uncontrolled: saved when the field is left or Enter is pressed. */}
            <Input
              key={item.name}
              aria-label={`Name of ${item.name}`}
              defaultValue={item.name}
              maxLength={60}
              className="hover:border-control focus:!border-control !border-transparent"
              onKeyDown={(event) => event.key === 'Enter' && event.currentTarget.blur()}
              onBlur={(event) => {
                const next = event.target.value.trim()
                if (next && next !== item.name) rename.mutate({ id: item.id, name: next })
                else event.target.value = item.name
              }}
            />
            <IconButton
              label={`Delete ${item.name}`}
              onClick={() => {
                if (window.confirm(`Delete "${item.name}"?`)) remove.mutate(item.id)
              }}
            >
              <Trash2 size={16} aria-hidden />
            </IconButton>
          </li>
        ))}
      </ul>
    </>
  )
}
