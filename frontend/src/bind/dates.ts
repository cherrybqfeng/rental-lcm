/** 本地日历日期（YYYY-MM-DD）。不能用 toISOString().slice(0,10)：那是 UTC 日期，东八区凌晨会差一天。 */
export function todayLocal(d: Date = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}
