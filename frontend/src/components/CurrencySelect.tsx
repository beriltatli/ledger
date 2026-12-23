import type { Account } from '../api/types'
import { CURRENCIES, type Currency } from '../lib/money'
import { Select } from './ui'

/** Reports never add currencies together, so users with several pick one. */
export function CurrencySelect({
  accounts = [],
  value,
  onChange,
}: {
  accounts?: Account[]
  value: Currency
  onChange: (currency: Currency) => void
}) {
  const used = CURRENCIES.filter((code) => accounts.some((account) => account.currency === code))
  if (used.length < 2) return null
  return (
    <Select
      aria-label="Currency"
      className="!w-24"
      value={value}
      onChange={(event) => onChange(event.target.value as Currency)}
    >
      {used.map((code) => (
        <option key={code}>{code}</option>
      ))}
    </Select>
  )
}
