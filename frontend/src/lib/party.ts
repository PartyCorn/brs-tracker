import { watch } from 'vue'
import { useAuth } from '@/stores/auth'
import type { Party } from '@/types'
import { buzz } from './haptics'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import { AWARDS } from './awards'
import { cached, save } from './offline'
import { appPrefs } from '@/stores/appPrefs'
import { fact, facts, refreshFacts } from './facts'

export const earned = () => cached<Party | null>('brs.party', null)

const union = <T>(a: T[] = [], b: T[] = []) => [...new Set([...a, ...b])]
/** Копия на устройстве нужна для офлайна, главная лежит на аккаунте. */
const merge = (a?: Party | null, b?: Party | null): Party | null =>
  a || b ? { awards: union(a?.awards, b?.awards), closed: union(a?.closed, b?.closed) } : null

/** Следит за данными и празднует новое. При самом первом запуске только запоминает. */
export function startParty() {
  const data = useData()
  const ui = useUi()
  const auth = useAuth()
  watch(() => appPrefs.theme, () => fact('theme')) // сменил тему: «Светлая сторона»
  watch(() => auth.user?.login, (login) => { if (login) refreshFacts() }, { immediate: true })
  watch(() => [data.loaded, data.viewing, data.subjects, data.kms, data.tasks, facts.value, data.semesters], () => {
    if (!data.loaded) return
    if (!auth.user || data.viewing !== null) return // архив не празднуем
    const old = merge(earned(), auth.user.party)
    const ctx = { list: data.statsList, kms: data.kms, tasks: data.tasks, facts: facts.value, sems: data.semesters.length }
    const got = AWARDS.filter((a) => a[4](ctx))
    const closed = data.statsList.filter((e) => e.stats.secured).map((e) => e.subject.id)
    const fresh = got.filter((a) => !old?.awards.includes(a[0]))
    const next = merge(old, { awards: fresh.map((a) => a[0]), closed })!
    save('brs.party', next)
    const server = auth.user.party
    if (!server || next.awards.some((x) => !server.awards.includes(x)) || next.closed.some((x) => !server.closed.includes(x))) {
      // без сети молча пропускаем: отправится при следующем изменении или запуске
      fetch('/api/auth/party', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(next) })
        .then(async (r) => { if (r.ok && auth.user) { auth.user.party = await r.json(); save('brs.party', merge(next, auth.user.party)) } })
        .catch(() => {})
    }
    if (!old) return
    const win = closed.some((id) => !old.closed.includes(id))
    if (win || fresh.length) buzz([30, 60, 30, 60, 80])
    ui.celebrate(fresh.map((a) => ({ icon: a[1], name: a[2], how: a[3] })))
  }, { deep: true })
}
