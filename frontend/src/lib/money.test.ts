import { describe, expect, it } from 'vitest'
import { formatMoney, formatRounded, parseMoney, toInput } from './money'

describe('parseMoney', () => {
  it.each([
    ['1.234,56', 123456],
    ['1234,5', 123450],
    ['1.234', 123400],
    ['₺ 12', 1200],
    ['-0,05', -5],
    ['0', 0],
  ])('reads %s', (text, minor) => expect(parseMoney(text)).toBe(minor))

  it.each(['', 'abc', '1,234.56', '12.34', '1,234', '1..000', '5,', '999.999.999.999.999'])(
    'rejects %s',
    (text) => expect(parseMoney(text)).toBeNull(),
  )
})

it('formats without floating point', () => {
  expect(formatMoney(123456789)).toBe('₺1.234.567,89')
  expect(formatMoney(-5, 'EUR')).toBe('−€0,05')
  expect(formatRounded(123450)).toBe('₺1.235')
})

it('round-trips through an input', () => {
  for (const minor of [0, 5, 100, 123456, -7890]) expect(parseMoney(toInput(minor))).toBe(minor)
})
