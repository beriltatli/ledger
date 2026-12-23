/** Money is an integer number of minor units (kuruş, cents), exactly as in the API. */

export const CURRENCIES = ['TRY', 'USD', 'EUR', 'GBP'] as const
export type Currency = (typeof CURRENCIES)[number]

const SYMBOLS: Record<Currency, string> = { TRY: '₺', USD: '$', EUR: '€', GBP: '£' }
const MAX_MINOR = 10 ** 13
const wholeFormat = new Intl.NumberFormat('tr-TR')

export interface MoneyParts {
  sign: string
  whole: string
  fraction: string
}

export function moneyParts(minor: number, currency: Currency = 'TRY'): MoneyParts {
  const absolute = Math.abs(minor)
  return {
    sign: minor < 0 ? '−' : '',
    whole: SYMBOLS[currency] + wholeFormat.format(Math.trunc(absolute / 100)),
    fraction: ',' + String(absolute % 100).padStart(2, '0'),
  }
}

export function formatMoney(minor: number, currency: Currency = 'TRY'): string {
  const { sign, whole, fraction } = moneyParts(minor, currency)
  return sign + whole + fraction
}

/** Rounded to whole units, for chart axes and sentences where kuruş are noise. */
export function formatRounded(minor: number, currency: Currency = 'TRY'): string {
  const rounded = Math.round(Math.abs(minor) / 100)
  return (minor < 0 && rounded > 0 ? '−' : '') + SYMBOLS[currency] + wholeFormat.format(rounded)
}

/** Parse Turkish notation ("1.234,56"). Returns null when the text is not an exact amount. */
export function parseMoney(text: string): number | null {
  const cleaned = text.replace(/[\s₺]/g, '').replace('−', '-')
  const match = /^(-?)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$/.exec(cleaned)
  if (!match) return null
  const [, sign, whole, fraction = ''] = match
  const minor = Number(whole.replaceAll('.', '')) * 100 + Number(fraction.padEnd(2, '0'))
  if (minor > MAX_MINOR) return null
  return sign && minor > 0 ? -minor : minor
}

/** The text an input shows for an existing amount. */
export function toInput(minor: number): string {
  const { sign, whole, fraction } = moneyParts(minor)
  return (sign ? '-' : '') + whole.slice(1) + fraction
}
