import { render, screen } from '@testing-library/react'
import { expect, it } from 'vitest'
import type { Budget } from '../api/types'
import { BudgetBar } from './BudgetBar'

const budget = (spent: number): Budget => ({
  id: 1,
  category_id: 1,
  category_name: 'Groceries',
  month: '2026-01-01',
  currency: 'TRY',
  limit_minor: 10000,
  spent_minor: spent,
  remaining_minor: 10000 - spent,
  is_over_budget: spent > 10000,
})

it('shows what is left', () => {
  const { container } = render(<BudgetBar budget={budget(2500)} />)
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '25')
  expect(container).toHaveTextContent('₺75,00 left')
})

it('says so in words when over budget, and caps the bar', () => {
  const { container } = render(<BudgetBar budget={budget(12500)} />)
  const bar = screen.getByRole('progressbar')
  expect(bar).toHaveAttribute('aria-valuenow', '100')
  expect(bar).toHaveAttribute('aria-valuetext', '125% spent')
  expect(container).toHaveTextContent('Over budget by ₺25,00')
})

it('does not draw a negative bar after a refund', () => {
  render(<BudgetBar budget={budget(-500)} />)
  expect(screen.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '0')
})
