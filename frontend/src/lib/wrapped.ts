// Итоги семестра: все цифры считаются здесь, чтобы слайды и картинка для друзей говорили одно и то же
import { kmDue, r2 } from '@/lib/calc'
import { addDays, fmtShort, parse } from '@/lib/dates'
import { AWARDS } from '@/lib/awards'
import { subjectColor } from '@/lib/events'
import { shortName } from '@/lib/names'
import type { Km, Subject, Task } from '@/types'
import type { Stats } from '@/lib/calc'

export interface Recap {
  name: string
  subjects: number
  kms: number
  done: number
  points: number
  avg: number
  tasks: number
  tasksDone: number
  starDone: number
  perfect: number
  rank: { name: string; color: string; value: number }[]
  best: { km: Km; subject: string; ratio: number } | null
  weeks: { start: string; n: number }[]
  hot: { n: number; label: string; index: number } | null
  graders: { name: string; n: number }[]
  awards: { icon: string; name: string; got: boolean }[]
  persona: { icon: string; title: string; text: string }
}

/** «Осенний семестр 2026/27»: с августа по январь осень, дальше весна */
export function semesterLabel(d = new Date()) {
  const m = d.getMonth() + 1
  const autumn = m >= 8 || m === 1 || (m === 2 && d.getDate() <= 15) // сессия тянется до середины февраля
  const start = m >= 8 ? d.getFullYear() : d.getFullYear() - 1
  return `${autumn ? 'Осенний' : 'Весенний'} семестр ${start}/${String(start + 1).slice(2)}`
}

export function buildRecap(input: { name: string; list: { subject: Subject; stats: Stats }[]; kms: Km[]; tasks: Task[]; awards: string[] }): Recap {
  const { list, kms, tasks } = input
  const done = kms.filter((k) => k.status === 'done').length
  const points = r2(list.reduce((s, e) => s + e.stats.now, 0))
  const rank = [...list].sort((a, b) => b.stats.now - a.stats.now).map((e) => ({ name: e.subject.name, color: subjectColor(list.map((x) => x.subject), e.subject.id), value: r2(e.stats.now) }))
  const scored = kms.filter((k) => k.got !== null && k.max_points > 0).map((k) => ({ km: k, ratio: (k.got as number) / k.max_points }))
  scored.sort((a, b) => b.ratio - a.ratio || b.km.max_points - a.km.max_points)
  const bestKm = scored[0]
  const perfect = scored.filter((x) => x.ratio >= 1).length

  const byWeek: Record<string, number> = {}
  for (const k of kms) {
    const d = kmDue(k)
    if (d) { const m = addDays(d, -((parse(d).getDay() + 6) % 7)); byWeek[m] = (byWeek[m] ?? 0) + 1 }
  }
  const keys = Object.keys(byWeek).sort()
  const weeks: Recap['weeks'] = []
  if (keys.length) for (let d = keys[0]; d <= keys[keys.length - 1] && weeks.length < 30; d = addDays(d, 7)) weeks.push({ start: d, n: byWeek[d] ?? 0 })
  const top = weeks.reduce((best, w, i) => (w.n > (weeks[best]?.n ?? 0) ? i : best), 0)
  const hot: Recap['hot'] = weeks.length && weeks[top].n ? { n: weeks[top].n, index: top, label: `${fmtShort(weeks[top].start)} – ${fmtShort(addDays(weeks[top].start, 6))}` } : null

  const count: Record<string, number> = {}
  for (const k of kms) if (k.grader) { const n = shortName(k.grader); count[n] = (count[n] ?? 0) + 1 }
  const graders = Object.entries(count).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([name, n]) => ({ name, n }))

  const got = new Set(input.awards)
  const share = list.length ? list.filter((e) => e.stats.secured).length / list.length : 0
  const persona = share === 1 && list.length
    ? { icon: '👑', title: 'Повелитель сессии', text: 'Все дисциплины закрыты. Остаётся принимать поздравления.' }
    : perfect >= 3
      ? { icon: '🎯', title: 'Перфекционист', text: `Максимум за КМ набран ${perfect} раз. Остальные завидуют.` }
      : (hot?.n ?? 0) >= 4
        ? { icon: '🔥', title: 'Мастер дедлайнов', text: `Неделя с ${hot?.n} сроками позади, а ты всё ещё здесь.` }
        : share >= 0.5
          ? { icon: '🚀', title: 'Уверенный ход', text: 'Больше половины дисциплин уже закрыто. Финиш рядом.' }
          : { icon: '🌱', title: 'Всё впереди', text: 'Семестр только набирает обороты, и это нормально.' }

  return {
    name: input.name, subjects: list.length, kms: kms.length, done, points,
    avg: list.length ? r2(points / list.length) : 0,
    tasks: tasks.length, tasksDone: tasks.filter((t) => t.done).length, starDone: tasks.filter((t) => t.done && t.star).length,
    perfect, rank,
    best: bestKm ? { km: bestKm.km, subject: list.find((e) => e.subject.id === bestKm.km.subject_id)?.subject.name ?? '', ratio: bestKm.ratio } : null,
    weeks, hot, graders,
    awards: AWARDS.map(([id, icon, name]) => ({ icon, name, got: got.has(id) })),
    persona,
  }
}
