import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/context'
import { Logo } from '../components/Logo'
import { Button, ErrorNote, Field, Input } from '../components/ui'

export function LoginPage() {
  const { login, register } = useAuth()
  const [isNew, setNew] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const field = (name: string) => String(form.get(name) ?? '')
    setBusy(true)
    setError(null)
    try {
      if (isNew) await register(field('name'), field('email'), field('password'))
      else await login(field('email'), field('password'))
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : 'Something went wrong.')
      setBusy(false)
    }
  }

  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-8 px-4 py-10">
      <Logo />
      <div>
        <h1 className="text-[28px] leading-tight font-semibold tracking-tight">
          {isNew ? 'Create your ledger' : 'Log in to your ledger'}
        </h1>
        <p className="text-muted mt-2">
          Budgets and balances that always add up, kept with double-entry bookkeeping.
        </p>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-4">
        {isNew && (
          <Field label="Full name">
            <Input name="name" required maxLength={120} autoComplete="name" />
          </Field>
        )}
        <Field label="Email">
          <Input name="email" type="email" required autoComplete="email" />
        </Field>
        <Field label="Password" hint={isNew ? 'At least 8 characters' : undefined}>
          <Input
            name="password"
            type="password"
            required
            minLength={isNew ? 8 : undefined}
            autoComplete={isNew ? 'new-password' : 'current-password'}
          />
        </Field>
        <ErrorNote error={error} />
        <Button type="submit" disabled={busy}>
          {isNew ? 'Create account' : 'Log in'}
        </Button>
      </form>
      <p className="text-muted text-sm">
        {isNew ? 'Already registered?' : 'New here?'}{' '}
        <button
          type="button"
          className="text-accent font-semibold hover:underline"
          onClick={() => {
            setNew(!isNew)
            setError(null)
          }}
        >
          {isNew ? 'Log in' : 'Create an account'}
        </button>
      </p>
    </main>
  )
}
