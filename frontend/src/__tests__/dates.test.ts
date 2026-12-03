import { describe, it, expect } from 'vitest'
import { todayLocal } from '../bind/dates'

describe('todayLocal', () => {
  it('取本地日历日期，不是 UTC 日期', () => {
    // 本地 2026-12-04 00:30：UTC+8 时 toISOString 会给出 12-03，本函数必须给 12-04
    expect(todayLocal(new Date(2026, 11, 4, 0, 30))).toBe('2026-12-04')
    expect(todayLocal(new Date(2026, 0, 5, 23, 59))).toBe('2026-01-05')
  })
})
