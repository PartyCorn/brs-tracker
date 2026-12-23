// Зачётная неделя и сессия: подписи и состояние по датам
import { diffDays, fmtShort, parse, today } from './dates'
import type { Period } from '@/types'

export const PERIOD_NAMES: Record<Exclude<Period, ''>, string> = { credits: 'Зачётная неделя', exams: 'Сессия' }
export const PERIOD_SHORT: Record<Exclude<Period, ''>, string> = { credits: 'Зачёты', exams: 'Сессия' }

/** «22–28 дек», «28 дек – 4 янв» или одна дата. */
export function fmtSpan(a: string | null, b: string | null): string {
  if (!a || !b) return ''
  if (a === b) return fmtShort(a)
  const x = parse(a)
  const y = parse(b)
  if (x.getMonth() === y.getMonth() && x.getFullYear() === y.getFullYear()) return `${x.getDate()}–${fmtShort(b)}`
  return `${fmtShort(a)} – ${fmtShort(b)}`
}

export type SpanState = 'none' | 'soon' | 'now' | 'past'
const days = (n: number) => `${n} ${n % 10 === 1 && n % 100 !== 11 ? 'день' : [2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100) ? 'дня' : 'дней'}`

/** Где мы относительно периода: ещё нет, идёт, прошёл. */
export function spanState(a: string | null, b: string | null): { state: SpanState; text: string } {
  if (!a || !b) return { state: 'none', text: 'даты не заданы' }
  const t = today()
  if (t < a) {
    const n = diffDays(t, a)
    return { state: 'soon', text: n === 1 ? 'начнётся завтра' : `начнётся через ${days(n)}` }
  }
  if (t <= b) {
    const n = diffDays(t, b)
    return { state: 'now', text: n === 0 ? 'идёт, сегодня последний день' : `идёт, осталось ${days(n)}` }
  }
  return { state: 'past', text: 'уже прошла' }
}
