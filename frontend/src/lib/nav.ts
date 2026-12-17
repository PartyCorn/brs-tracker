// Переходы из уведомлений: по нажатию на push и на запись в ленте открывается нужный экран
import { nextTick } from 'vue'
import { useData } from '@/stores/data'
import { useUi, type Tab } from '@/stores/ui'
import type { Target } from '@/types'
import { fact } from './facts'
import { markRead } from './inbox'

const TABS: Tab[] = ['subjects', 'tasks', 'events']
const num = (v: string | null) => (v && /^\d+$/.test(v) ? Number(v) : undefined)

/** Адрес вида /?to=km&subject=3&km=12&n=45 → куда идти и какая запись ленты. */
export function parseTarget(q: URLSearchParams): { target: Target | null; n?: number } {
  const to = q.get('to') as Target['to'] | null
  if (!to || !['km', 'task', 'tab', 'pulse', 'inbox'].includes(to)) return { target: null }
  const tab = q.get('tab') as Tab | null
  return { target: { to, subject: num(q.get('subject')), km: num(q.get('km')), task: num(q.get('task')), tab: tab && TABS.includes(tab) ? tab : undefined }, n: num(q.get('n')) }
}

/** Открывает экран уведомления. Шторки, оставшиеся от прошлого, сначала закрываются, если fresh. */
export async function openTarget(t: Target, opts: { fresh?: boolean; read?: number; push?: boolean } = {}) {
  const ui = useUi()
  const data = useData()
  if (opts.read) markRead([opts.read])
  if (opts.fresh) await ui.closeAll()
  if (t.to === 'inbox') { ui.open('inbox'); return }
  if (t.to === 'pulse') { ui.open('pulse'); return }
  // оценка могла прийти, пока приложение было закрыто, а уведомления ведут на текущий семестр
  if (data.viewing !== null) await data.view(null).catch(() => {})
  else await data.load().catch(() => {})
  if (t.to === 'tab') { ui.tab = t.tab ?? 'subjects'; return }
  if (t.to === 'task') {
    const task = data.tasks.find((x) => x.id === t.task)
    if (!task) { ui.toast('Эта задача уже удалена или в архиве'); return }
    ui.tab = 'tasks'
    ui.open('taskForm', { id: task.id })
    return
  }
  const km = data.kms.find((x) => x.id === t.km)
  const subject = data.subjects.find((x) => x.id === (km?.subject_id ?? t.subject))
  if (!subject) { ui.toast('Эта работа уже удалена или в архиве'); return }
  ui.tab = 'subjects'
  ui.open('subject', { id: subject.id })
  if (km) {
    if (opts.push) fact('call') // пришёл по нажатию на push
    await nextTick() // шторка дисциплины должна успеть появиться под КМ
    ui.open('kmForm', { subjectId: subject.id, id: km.id })
  }
}
