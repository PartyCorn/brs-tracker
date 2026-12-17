// Офлайн: изменения копятся в очереди и уходят на сервер по порядку, когда появляется сеть
import { reactive } from 'vue'

interface Op { method: string; url: string; body?: any; tmp?: number }
const load = <T>(k: string, d: T): T => { try { return JSON.parse(localStorage.getItem(k) || '') } catch { return d } }
export const save = (k: string, v: unknown) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch { /* нет места */ } }
export const cached = load

export const sync = reactive({ queue: load<Op[]>('brs.queue', []), offline: !navigator.onLine })
const ids = load<Record<string, number>>('brs.ids', {}) // временный id -> настоящий
export const queueable = (method: string, url: string) => method !== 'GET' && /^\/api\/(subjects|kms|tasks|reset)/.test(url)

let seq = 0
export function enqueue(method: string, url: string, body?: any): any {
  const tmp = method === 'POST' && url !== '/api/reset' ? -(Date.now() * 100 + (seq++ % 100)) : undefined
  sync.queue.push({ method, url, body, tmp })
  save('brs.queue', sync.queue)
  const id = tmp ?? Number(url.split('/').pop())
  const now = new Date().toISOString().slice(0, 19)
  return { ...body, id, prep_eff: body?.prep === 'auto' ? 'normal' : body?.prep, created_at: now, updated_at: now }
}

const real = (v: any) => ids[String(v)] ?? v
let busy = false
/** Отправляет очередь. Возвращает true, если что-то ушло. */
export async function flush(onReject: (m: string) => void): Promise<boolean> {
  if (busy || !sync.queue.length) return false
  busy = true
  let sent = false
  try {
    while (sync.queue.length) {
      const op = sync.queue[0]
      const body = op.body && { ...op.body }
      if (body) for (const k of ['subject_id', 'km_id']) if (body[k]) body[k] = real(body[k])
      if (body?.ids) body.ids = body.ids.map(real)
      const r = await fetch(op.url.replace(/-\d+$/, (m) => String(real(m))), {
        method: op.method, headers: { 'Content-Type': 'application/json' }, body: body && JSON.stringify(body),
      })
      if (r.status === 401 || r.status >= 500) break // повторим позже
      if (!r.ok) onReject('Часть офлайн-изменений сервер не принял')
      else if (op.tmp) { ids[String(op.tmp)] = (await r.json()).id; save('brs.ids', ids) }
      sync.queue.shift()
      save('brs.queue', sync.queue)
      sent = true
    }
    sync.offline = false
  } catch { sync.offline = true } finally { busy = false }
  return sent
}

export function forget() {
  sync.queue.splice(0)
  for (const k of ['brs.queue', 'brs.ids', 'brs.data', 'brs.user', 'brs.party', 'brs.news', 'brs.inbox', 'brs.sems']) localStorage.removeItem(k)
}
