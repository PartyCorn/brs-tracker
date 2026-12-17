// Отладочные параметры адреса (?theme=winter, ?recap=1): запоминаются на вкладке и убираются из адреса
export function debugParam(name: string): string | null {
  const q = new URLSearchParams(location.search)
  const key = `brs.debug.${name}`
  if (q.has(name)) {
    const v = q.get(name) ?? ''
    if (v) sessionStorage.setItem(key, v)
    else sessionStorage.removeItem(key)
    q.delete(name)
    const rest = q.toString()
    history.replaceState(history.state, '', location.pathname + (rest ? '?' + rest : '') + location.hash)
  }
  return sessionStorage.getItem(key)
}
