// сначала сеть, кэш только запасной; запросы к API не кэшируем
const V = 'brs-v8'
const SHELL = ['/', '/manifest.webmanifest']

self.addEventListener('install', (e) => {
  // один недоступный файл не должен ломать установку воркера
  e.waitUntil(caches.open(V).then(async (c) => {
    // вместе со страницей сразу кладём её скрипты и стили, чтобы офлайн работал с первого визита
    const html = await fetch('/').then((r) => r.text()).catch(() => '')
    const assets = [...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map((m) => m[1])
    await Promise.all([...SHELL, ...assets].map((u) => c.add(u).catch(() => {})))
  }))
  self.skipWaiting()
})
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== V).map((x) => caches.delete(x)))))
  self.clients.claim()
})
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url)
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/')) return
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        if (r.ok) { const c = r.clone(); caches.open(V).then((x) => x.put(e.request, c)) }
        return r
      })
      .catch(() => caches.match(e.request).then((r) => r || (e.request.mode === 'navigate' ? caches.match('/') : Response.error()))),
  )
})

// уведомления
self.addEventListener('push', (e) => {
  let d = {}
  try { d = e.data.json() } catch { d = { body: e.data ? e.data.text() : '' } }
  e.waitUntil(Promise.all([
    self.registration.showNotification(d.title || 'БРС', {
      body: d.body || '', tag: d.tag || 'brs', icon: '/icon-192.png', badge: '/badge-96.png', actions: d.actions || [],
      data: { url: d.url || '/', act: d.act || null, body: d.body || '' },
    }),
    // открытое приложение сразу подтянет ленту и данные
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => list.forEach((c) => c.postMessage({ type: 'push' }))),
  ]))
})
// нажатие на уведомление: открытое приложение переходит на нужный экран, закрытое запускается сразу на нём
const reopen = (url) => self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(async (list) => {
  const w = list.find((c) => 'focus' in c)
  if (!w) return self.clients.openWindow(url)
  try { await w.focus() } catch { /* iOS может отказать, сообщение всё равно дойдёт */ }
  w.postMessage({ type: 'nav', url })
})
self.addEventListener('notificationclick', (e) => {
  const n = e.notification
  const d = n.data || {}
  n.close()
  if (e.action && d.act) {
    // кнопка прямо в уведомлении: отправляем действие и коротко подтверждаем
    e.waitUntil(fetch('/api/auth/me', { credentials: 'same-origin' }).then(() => fetch('/api/act', {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...d.act, action: e.action }),
    })).then(async (r) => {
      if (!r.ok) throw new Error(String(r.status))
      await self.registration.showNotification(e.action === 'done' ? 'Отмечено' : 'Напомню завтра', { body: d.body, tag: n.tag, silent: true, icon: '/icon-192.png', badge: '/badge-96.png' })
      await new Promise((ok) => setTimeout(ok, 3500))
      const l = await self.registration.getNotifications({ tag: n.tag })
      l.forEach((x) => x.close())
    }).catch(() => reopen(d.url || '/')))
    return
  }
  e.waitUntil(reopen(d.url || '/'))
})
