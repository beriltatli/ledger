import { X } from 'lucide-react'
import {
  useEffect,
  useId,
  useRef,
  type ComponentProps,
  type ReactElement,
  type ReactNode,
  cloneElement,
} from 'react'

const cx = (...names: (string | false | undefined)[]) => names.filter(Boolean).join(' ')

const VARIANTS = {
  primary: 'bg-accent text-white hover:bg-accent-dark',
  secondary: 'border border-control bg-surface hover:bg-ground',
  ghost: 'text-muted hover:bg-neutral-soft hover:text-ink',
  danger: 'text-negative hover:bg-negative-soft',
}

interface ButtonProps extends ComponentProps<'button'> {
  variant?: keyof typeof VARIANTS
}

export function Button({ variant = 'primary', className, type = 'button', ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={cx(
        'rounded-control inline-flex h-10 shrink-0 items-center justify-center gap-2 px-4 text-sm font-semibold whitespace-nowrap transition-colors active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50',
        VARIANTS[variant],
        className,
      )}
      {...props}
    />
  )
}

export function IconButton({ label, className, ...props }: ButtonProps & { label: string }) {
  return (
    <Button
      variant="ghost"
      aria-label={label}
      title={label}
      className={cx('w-10 !px-0', className)}
      {...props}
    />
  )
}

const CONTROL =
  'h-10 w-full min-w-0 rounded-control border border-control bg-surface px-3 text-sm placeholder:text-muted disabled:bg-ground'

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input className={cx(CONTROL, className)} {...props} />
}

export function Select({ className, ...props }: ComponentProps<'select'>) {
  return <select className={cx(CONTROL, 'pr-2', className)} {...props} />
}

interface FieldProps {
  label: string
  hint?: string
  className?: string
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}

/** Ties a visible label and an optional hint to one control. */
export function Field({ label, hint, className, children }: FieldProps) {
  const id = useId()
  return (
    <div className={cx('flex min-w-0 flex-col gap-1.5', className)}>
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      {cloneElement(children, { id, 'aria-describedby': hint ? `${id}-hint` : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="text-muted text-[13px]">
          {hint}
        </p>
      )}
    </div>
  )
}

interface CardProps {
  title?: ReactNode
  caption?: ReactNode
  action?: ReactNode
  className?: string
  children: ReactNode
}

export function Card({ title, caption, action, className, children }: CardProps) {
  return (
    <section className={cx('rounded-card border-line bg-surface min-w-0 border p-6', className)}>
      {(title || action) && (
        <header className="mb-5 flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold">{title}</h2>
            {caption && <p className="text-muted text-sm">{caption}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}

export function PageHeader({
  title,
  subtitle,
  children,
}: {
  title: string
  subtitle?: ReactNode
  children?: ReactNode
}) {
  return (
    <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[28px] leading-tight font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="text-muted mt-1">{subtitle}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  )
}

export function Modal({
  title,
  onClose,
  children,
  wide = false,
}: {
  title: string
  onClose: () => void
  children: ReactNode
  wide?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => dialog?.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(event) => {
        event.preventDefault()
        onClose()
      }}
      className={cx(
        'rounded-card bg-surface text-ink m-auto max-h-[92dvh] w-[calc(100%-2rem)] overflow-y-auto p-6 shadow-xl',
        wide ? 'max-w-3xl' : 'max-w-md',
      )}
    >
      <header className="mb-5 flex items-center justify-between gap-4">
        <h2 id={titleId} className="text-xl font-semibold">
          {title}
        </h2>
        <IconButton label="Close" onClick={onClose}>
          <X size={18} aria-hidden />
        </IconButton>
      </header>
      {children}
    </dialog>
  )
}

export function ErrorNote({ error }: { error: Error | string | null | undefined }) {
  if (!error) return null
  return (
    <p
      role="alert"
      className="rounded-control bg-negative-soft text-negative-ink px-3 py-2 text-sm font-medium"
    >
      {typeof error === 'string' ? error : error.message}
    </p>
  )
}

export function Empty({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-4 px-4 py-10 text-center">
      <p className="text-muted max-w-md">{children}</p>
      {action}
    </div>
  )
}

/** Shows a placeholder, an error with a retry, or the data. */
export function Loaded<T>({
  query,
  children,
  height = 160,
}: {
  query: { data: T | undefined; error: Error | null; refetch: () => unknown }
  children: (data: T) => ReactNode
  height?: number
}) {
  if (query.data !== undefined) return children(query.data)
  if (query.error)
    return (
      <div className="flex flex-col items-start gap-3">
        <ErrorNote error={query.error} />
        <Button variant="secondary" onClick={() => query.refetch()}>
          Try again
        </Button>
      </div>
    )
  return (
    <div
      role="status"
      aria-label="Loading"
      style={{ height }}
      className="bg-ground animate-pulse rounded-xl"
    />
  )
}
