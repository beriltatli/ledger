import { ChevronLeft, ChevronRight } from 'lucide-react'
import { addMonths, formatMonth } from '../lib/dates'
import { IconButton } from './ui'

export function MonthPicker({
  month,
  onChange,
}: {
  month: string
  onChange: (month: string) => void
}) {
  return (
    <div className="flex items-center">
      <IconButton label="Previous month" onClick={() => onChange(addMonths(month, -1))}>
        <ChevronLeft size={18} aria-hidden />
      </IconButton>
      <span aria-live="polite" className="min-w-36 text-center font-medium">
        {formatMonth(month)}
      </span>
      <IconButton label="Next month" onClick={() => onChange(addMonths(month, 1))}>
        <ChevronRight size={18} aria-hidden />
      </IconButton>
    </div>
  )
}
