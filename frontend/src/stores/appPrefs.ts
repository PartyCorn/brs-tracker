import { watchEffect } from 'vue'
import { persisted } from '@/lib/persist'

export const appPrefs = persisted('brs.app', { theme: 'dark', accent: '', vibro: true, now: false, fx: true, recapOff: '', recapSeen: '' })

const light = window.matchMedia('(prefers-color-scheme: light)')
const rgb = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16))
const lum = (c: number[]) => c.map((v) => v / 255).map((v) => (v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4)).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0)
const ratio = (a: number[], b: number[]) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05) }
/** Акцент должен читаться на фоне темы: слишком бледный темним, слишком тёмный светлим. */
function readable(hex: string, light: boolean) {
  const bg = rgb(light ? '#ffffff' : '#1a1b1f')
  let c = rgb(hex)
  for (let i = 0; i < 20 && ratio(c, bg) < (light ? 4.5 : 4); i++) c = c.map((v) => Math.round(light ? v * .9 : v + (255 - v) * .1))
  return { color: `rgb(${c.join(',')})`, on: ratio(c, [255, 255, 255]) >= 2.8 ? '#fff' : '#10131a' }
}
const apply = () => {
  const t = appPrefs.theme === 'system' ? (light.matches ? 'light' : 'dark') : appPrefs.theme
  document.documentElement.dataset.theme = t
  const st = document.documentElement.style
  if (appPrefs.accent) {
    const a = readable(appPrefs.accent, t === 'light')
    st.setProperty('--primary', a.color)
    st.setProperty('--on-primary', a.on)
  } else { st.removeProperty('--primary'); st.removeProperty('--on-primary') }
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', t === 'light' ? '#f4f5f7' : '#0f1012')
}
watchEffect(apply)
light.addEventListener('change', apply)
