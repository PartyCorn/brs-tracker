import { SUBJECT_COLORS } from '@/config'
import type { Km, Prep, Subject, SubjectEvent, Task } from '@/types'
import { calcSubject, cmpDate, kmDue, kmTaskDates } from './calc'
import { EV_NAMES, needPoints } from './subjectEvents'
import { daysFromToday, fmtShort, today } from './dates'

export interface EvPrefs {
  kind: 'all' | 'km' | 'task' | 'ev' // фильтр по типу
  showDone: boolean
  flags: boolean
  group: 'time' | 'subject'
  subject: number | null // фильтр по дисциплине
}
export const EV_DEFAULTS: EvPrefs = { kind: 'all', showDone: false, flags: true, group: 'time', subject: null }

export interface EvItem {
  key: string
  kind: 'km' | 'task' | 'ev'
  id: number
  subjectId: number | null
  subject: string
  color: string
  title: string
  start: string | null // срок сдачи от
  end: string | null // срок сдачи до
  flag: string | null // мой дедлайн
  due: string | null // главный срок
  state: 'open' | 'done' | 'missed' | 'wait'
  points: string // «5/10» для КМ
  prep: Exclude<Prep, 'auto'>
}
export interface Badge { big: string; small: string; tone: '' | 'info' | 'warn' | 'bad' | 'ok' }

/** Цвет дисциплины не зависит от порядка важности, чтобы не прыгал. */
export const subjectColor = (subjects: Subject[], id: number | null) => {
  const i = [...subjects].sort((a, b) => a.id - b.id).findIndex((s) => s.id === id)
  const own = subjects.find((s) => s.id === id)?.color
  if (own === 'none') return '#6b7280'
  if (own) return own
  return i < 0 ? '#6b7280' : SUBJECT_COLORS[i % SUBJECT_COLORS.length]
}

export function buildItems(subjects: Subject[], kms: Km[], tasks: Task[], prefs: EvPrefs, events: SubjectEvent[] = []): EvItem[] {
  const name = (id: number | null) => subjects.find((s) => s.id === id)?.name ?? 'Без дисциплины'
  const base = (subjectId: number | null) => ({ subjectId, subject: name(subjectId), color: subjectColor(subjects, subjectId) })
  const out: EvItem[] = kms.map((k) => ({
    ...base(k.subject_id), key: 'k' + k.id, kind: 'km', id: k.id, title: k.title,
    start: k.window_start ?? k.window_end, end: k.window_end ?? k.window_start, flag: k.deadline, due: kmDue(k),
    state: k.status, points: `${k.got ?? '–'}/${k.max_points}`, prep: k.prep_eff,
  }))
  // задача, которая просто копия своего КМ (то же название и те же даты), уже показана самим КМ.
  // Все остальные задачи, в том числе привязанные к КМ вручную, показываем.
  const kmById = new Map(kms.map((k) => [k.id, k]))
  for (const t of tasks) {
    const km = t.km_id !== null ? kmById.get(t.km_id) : undefined
    const d = km && kmTaskDates(km)
    if (km && d && t.title === km.title && t.start === d.start && t.deadline === d.deadline) continue
    out.push({
      ...base(t.subject_id), key: 't' + t.id, kind: 'task', id: t.id, title: t.title,
      start: t.start ?? t.deadline, end: t.deadline ?? t.start, flag: null, due: t.deadline,
      state: t.done ? 'done' : 'open', points: '', prep: t.prep_eff,
    })
  }
  // консультации, зачёты и экзамены работают как сроки: у каждого дата, время и сколько баллов нужно
  for (const e of events) {
    const s = subjects.find((x) => x.id === e.subject_id)
    if (!s) continue
    const need = needPoints(e.kind, s, calcSubject(s, kms))
    out.push({
      ...base(s.id), key: 'e' + e.id, kind: 'ev', id: e.id, title: EV_NAMES[e.kind],
      start: e.day, end: e.day, flag: null, due: e.day, state: e.day >= today() ? 'open' : 'done',
      points: [e.time, e.room, need?.short].filter(Boolean).join(' · '), prep: 'big',
    })
  }
  return out
    .filter((e) => (prefs.showDone || e.state === 'open' || e.state === 'wait') && (prefs.subject === null || e.subjectId === prefs.subject) && (prefs.kind === 'all' || prefs.kind === e.kind))
    .sort((a, b) => cmpDate(a.due, b.due))
}

/** Крупная и мелкая подпись справа: сколько осталось. */
export function badge(e: EvItem): Badge {
  if (e.state === 'done') return { big: 'готово', small: e.kind === 'km' ? 'сдано' : 'выполнено', tone: 'ok' }
  if (e.state === 'missed') return { big: 'пропущено', small: '', tone: 'bad' }
  if (e.state === 'wait') return { big: 'ждём', small: 'оценку', tone: 'info' }
  if (!e.due) return { big: '', small: 'без срока', tone: '' }
  const n = daysFromToday(e.due)
  // «с даты» только для окна из нескольких дней, у однодневного события просто «до»
  const notOpen = !!e.start && e.start !== e.due && daysFromToday(e.start) > 0
  const small = notOpen ? `с ${fmtShort(e.start!)}` : `до ${fmtShort(e.due)}`
  if (n < 0) return { big: `${-n} дн`, small: 'просрочено', tone: 'bad' }
  if (n === 0) return { big: 'сегодня', small, tone: 'warn' }
  if (n === 1) return { big: 'завтра', small, tone: 'warn' }
  return { big: `${n} дн`, small, tone: n <= 3 ? 'warn' : notOpen ? 'info' : '' }
}

export const SECTIONS = ['Просрочено', 'Сегодня', 'Завтра', 'Ближайшие 7 дней', 'Позже', 'Без срока', 'Ждут оценки', 'Готово']
/** Разделы с этого номера свёрнуты по умолчанию: только «Готово». Всё остальное видно сразу. */
export const FIRST_COLLAPSED = 7

export function section(e: EvItem): number {
  if (e.state === 'wait') return 6
  if (e.state !== 'open') return 7
  if (!e.due) return 5
  const n = daysFromToday(e.due)
  return n < 0 ? 0 : n === 0 ? 1 : n === 1 ? 2 : n <= 7 ? 3 : 4
}

/** Событие «касается» дня, если в этот день срок, флажок или край окна сдачи. */
export const touches = (e: EvItem, day: string) => [e.due, e.flag, e.start, e.end].includes(day)

/** Доля пройденного окна сдачи от 0 до 1 и положение флажка. null, если окно в один день. */
export function windowBar(e: EvItem) {
  if (!e.start || !e.end || e.start === e.end) return null
  const total = daysFromToday(e.end) - daysFromToday(e.start)
  const at = (d: string) => Math.max(0, Math.min(1, (daysFromToday(d) - daysFromToday(e.start!)) / total))
  const t = today()
  return { fill: at(t), flag: e.flag ? at(e.flag) : null }
}
