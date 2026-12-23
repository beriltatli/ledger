/** Dates travel as ISO strings. These helpers use local calendar days and never shift to UTC. */

const pad = (value: number) => String(value).padStart(2, '0')

export function toIso(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

export function fromIso(iso: string): Date {
  const [year, month, day] = iso.split('-').map(Number)
  return new Date(year, month - 1, day)
}

export const today = () => toIso(new Date())
export const monthStart = (iso: string) => iso.slice(0, 8) + '01'

export function addMonths(iso: string, months: number): string {
  const date = fromIso(monthStart(iso))
  return toIso(new Date(date.getFullYear(), date.getMonth() + months, 1))
}

export function monthEnd(iso: string): string {
  const date = fromIso(iso)
  return toIso(new Date(date.getFullYear(), date.getMonth() + 1, 0))
}

const format = (options: Intl.DateTimeFormatOptions) => {
  const formatter = new Intl.DateTimeFormat('en-GB', options)
  return (iso: string) => formatter.format(fromIso(iso))
}

export const formatDate = format({ day: '2-digit', month: 'short', year: 'numeric' })
export const formatDay = format({ day: 'numeric', month: 'short' })
export const formatMonth = format({ month: 'long', year: 'numeric' })
export const formatMonthShort = format({ month: 'short' })
