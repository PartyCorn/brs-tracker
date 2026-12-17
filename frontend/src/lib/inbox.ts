// Лента уведомлений в приложении: всё, что приходило push, можно открыть позже
import { computed, ref } from 'vue'
import type { InboxItem } from '@/types'
import { fact } from './facts'
import { cached, save } from './offline'

export const inbox = ref<InboxItem[]>(cached<InboxItem[]>('brs.inbox', []))
export const unread = computed(() => inbox.value.filter((i) => !i.read).length)
const keep = () => {
  save('brs.inbox', inbox.value)
  if (inbox.value.length >= 5 && !unread.value) fact('zero')
}
const post = (url: string, method = 'POST', body?: unknown) =>
  fetch(url, { method, credentials: 'same-origin', headers: body ? { 'Content-Type': 'application/json' } : undefined, body: body ? JSON.stringify(body) : undefined }).catch(() => {})

// без сети остаётся то, что было; ошибки не показываем
export const loadInbox = () => fetch('/api/inbox', { credentials: 'same-origin' }).then(async (r) => {
  if (r.ok) { inbox.value = (await r.json()).items; keep(); if (inbox.value.length >= 10) fact('mail') }
}).catch(() => {})

export function markRead(ids: number[]) {
  const set = new Set(ids)
  const fresh = inbox.value.filter((i) => set.has(i.id) && !i.read)
  if (!fresh.length) return
  fresh.forEach((i) => { i.read = true })
  keep()
  post('/api/inbox/read', 'POST', { ids: fresh.map((i) => i.id) })
}
export function markAll() {
  inbox.value.forEach((i) => { i.read = true })
  keep()
  post('/api/inbox/read', 'POST', { all: true })
}
export function removeItem(id: number) {
  inbox.value = inbox.value.filter((i) => i.id !== id)
  keep()
  post(`/api/inbox/${id}`, 'DELETE')
}
export function clearInbox() {
  inbox.value = []
  keep()
  post('/api/inbox', 'DELETE')
}
