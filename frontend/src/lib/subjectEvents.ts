// Консультации, зачёты и экзамены дисциплины: подписи, срок и сколько баллов нужно
import { CFG } from '@/config'
import type { EvKind, Subject, SubjectEvent } from '@/types'
import { diffDays, fmtShort, today } from './dates'
import type { Stats } from './calc'

export const EV_NAMES: Record<EvKind, string> = { consult: 'Консультация', credit: 'Зачёт', course: 'Курсовая', exam: 'Экзамен' }
export const EV_SHORT: Record<EvKind, string> = { consult: 'Консульт.', credit: 'Зачёт', course: 'Курсовая', exam: 'Экзамен' }
export const EV_TO: Record<EvKind, string> = { consult: 'консультации', credit: 'зачёту', course: 'курсовой', exam: 'экзамену' } // «К экзамену»
export const EV_ORDER: EvKind[] = ['consult', 'credit', 'course', 'exam']

/** Сколько баллов нужно на экзамене или зачёте, чтобы закрыть цель. null: для консультации или если уже сдано. */
export function needPoints(kind: EvKind, s: Subject, st: Stats): { n: number; text: string; short: string } | null {
  if (kind === 'consult' || kind === 'course' || s.exam !== null) return null // курсовая оценивается отдельно
  const base = s.att + s.ach + s.exam_bonus + st.parts.ctl
  const n = Math.ceil(st.thr - base - 1e-9)
  const where = kind === 'exam' ? 'на экзамене' : 'на зачёте'
  if (n <= 0) return { n: 0, text: 'Для цели баллов уже хватает', short: 'баллов хватает' }
  if (n > CFG.exam) return { n, text: `Цель недостижима: нужно ${n}, а максимум ${CFG.exam}`, short: `нужно ${n}, макс. ${CFG.exam}` }
  return { n, text: `Для цели нужно ${n} из ${CFG.exam} ${where}`, short: `нужно ${n}` }
}

export const evLeft = (e: SubjectEvent) => diffDays(today(), e.day)
export const evWhen = (e: SubjectEvent) => `${fmtShort(e.day)}${e.time ? ', ' + e.time : ''}`
/** Тон по близости: за неделю предупреждение, за три дня тревога. */
export function evTone(e: SubjectEvent): '' | 'warn' | 'bad' {
  const n = evLeft(e)
  return n < 0 ? '' : n <= 3 ? 'bad' : n <= 7 ? 'warn' : ''
}
export function evLeftText(e: SubjectEvent): string {
  const n = evLeft(e)
  if (n < 0) return 'прошло'
  return n === 0 ? 'сегодня' : n === 1 ? 'завтра' : `через ${n} дн.`
}
/** Коротко для плитки: «сегодня», «завтра», «3 дн.». */
export const evLeftShort = (e: SubjectEvent) => { const n = evLeft(e); return n <= 0 ? 'сегодня' : n === 1 ? 'завтра' : `${n} дн.` }

/** Ближайшие ещё не прошедшие события дисциплины по порядку дат. */
export const upcomingEvents = (list: SubjectEvent[], limit = 99) =>
  list.filter((e) => evLeft(e) >= 0).sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : a.id - b.id)).slice(0, limit)

/** Подпись на плитке: «Экзамен 12 янв», а в последние два дня «Экзамен завтра». */
export const evChipText = (e: SubjectEvent) => `${EV_SHORT[e.kind]} ${evLeft(e) <= 1 ? evLeftShort(e) : fmtShort(e.day)}`
