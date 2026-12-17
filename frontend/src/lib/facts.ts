// Действия, по которым не видно из данных, что человек их сделал (включил push, открыл архив).
// Достижение, однажды полученное, хранится на аккаунте, поэтому флаги нужны только на этом устройстве.
import { ref } from 'vue'
import { cached, save } from './offline'
import { isStandalone } from './pwa'

export const facts = ref<string[]>(cached<string[]>('brs.facts', []))
export function fact(id: string) {
  if (facts.value.includes(id)) return
  facts.value = [...facts.value, id]
  save('brs.facts', facts.value)
}

const get = (url: string) => fetch(url, { credentials: 'same-origin' }).then((r) => (r.ok ? r.json() : null)).catch(() => null)
/** Что известно только серверу: подключён ли Пульс и включены ли уведомления. */
export async function refreshFacts() {
  if (isStandalone()) fact('app')
  const [pulse, notify] = await Promise.all([get('/api/pulse'), get('/api/notify/prefs')])
  if (pulse?.status === 'ok') fact('pulse')
  if (notify?.enabled) fact('push')
  if (notify?.mute_until) fact('quiet')
}
