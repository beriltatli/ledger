import { moneyParts, type Currency } from '../lib/money'

interface Props {
  minor: number
  currency?: Currency
  /** Prefix positive amounts with a plus sign and colour them as income. */
  income?: boolean
  className?: string
}

/** An amount with its kuruş set smaller, so the figure that matters reads first. */
export function Amount({ minor, currency = 'TRY', income = false, className = '' }: Props) {
  const { sign, whole, fraction } = moneyParts(minor, currency)
  return (
    <span
      className={`tabular whitespace-nowrap ${income && minor > 0 ? 'text-positive' : ''} ${className}`}
    >
      {income && minor > 0 ? '+' : sign}
      {whole}
      <span className="text-[0.8em] opacity-80">{fraction}</span>
    </span>
  )
}
