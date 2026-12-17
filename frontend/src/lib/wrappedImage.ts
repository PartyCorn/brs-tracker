// Картинка итогов для сторис: рисуется на canvas, чтобы её можно было отправить друзьям
import type { Recap } from './wrapped'

const W = 1080
const H = 1920
const INK = '#101114'
const LIME = '#d7ff3a'
const PAPER = '#f5f3ee'
const FONT = '"SF Pro Display", Inter, "Helvetica Neue", Arial, system-ui, sans-serif'

function rr(c: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const k = Math.min(r, w / 2, h / 2)
  c.beginPath()
  c.moveTo(x + k, y); c.arcTo(x + w, y, x + w, y + h, k); c.arcTo(x + w, y + h, x, y + h, k); c.arcTo(x, y + h, x, y, k); c.arcTo(x, y, x + w, y, k); c.closePath()
}
function fit(c: CanvasRenderingContext2D, text: string, max: number) {
  if (c.measureText(text).width <= max) return text
  let t = text
  while (t.length > 1 && c.measureText(t + '…').width > max) t = t.slice(0, -1)
  return t.trimEnd() + '…'
}
const num = (n: number) => String(n).replace('.', ',')

export async function renderCard(r: Recap): Promise<Blob> {
  const cv = document.createElement('canvas')
  cv.width = W; cv.height = H
  const c = cv.getContext('2d')!
  c.fillStyle = INK; c.fillRect(0, 0, W, H)
  // огромные кольца позади: единственное украшение
  c.strokeStyle = 'rgba(215,255,58,.1)'; c.lineWidth = 3
  for (let i = 1; i <= 6; i++) { c.beginPath(); c.arc(W, 0, i * 170, 0, Math.PI * 2); c.stroke() }

  c.textBaseline = 'alphabetic'; c.textAlign = 'left'
  c.fillStyle = LIME; c.font = `800 34px ${FONT}`
  ;(c as any).letterSpacing = '8px'
  c.fillText('ИТОГИ СЕМЕСТРА', 90, 150)
  ;(c as any).letterSpacing = '0px'
  c.fillStyle = 'rgba(245,243,238,.6)'; c.font = `600 40px ${FONT}`
  c.fillText(r.name, 90, 215)

  c.fillStyle = LIME; c.font = `900 420px ${FONT}`
  c.fillText(String(r.done), 80, 640)
  const w = c.measureText(String(r.done)).width
  c.fillStyle = PAPER; c.font = `800 58px ${FONT}`
  c.fillText(`КМ сдано`, 110 + w, 560)
  c.fillStyle = 'rgba(245,243,238,.6)'; c.font = `600 44px ${FONT}`
  c.fillText(`из ${r.kms}`, 110 + w, 625)

  // три коротких числа
  const stats: [string, string][] = [[num(r.points), 'баллов'], [String(r.subjects), 'дисциплин'], [String(r.tasksDone), 'задач']]
  stats.forEach(([v, l], i) => {
    const x = 90 + i * 300
    c.fillStyle = PAPER; c.font = `900 96px ${FONT}`; c.fillText(v, x, 800)
    c.fillStyle = 'rgba(245,243,238,.55)'; c.font = `600 36px ${FONT}`; c.fillText(l, x, 852)
  })

  // рейтинг дисциплин
  c.fillStyle = 'rgba(245,243,238,.5)'; c.font = `800 30px ${FONT}`
  ;(c as any).letterSpacing = '6px'; c.fillText('ЛУЧШИЕ ДИСЦИПЛИНЫ', 90, 980); (c as any).letterSpacing = '0px'
  r.rank.slice(0, 5).forEach((e, i) => {
    const y = 1030 + i * 118
    c.fillStyle = PAPER; c.font = `700 40px ${FONT}`
    c.fillText(fit(c, e.name, 700), 90, y + 40)
    c.textAlign = 'right'; c.font = `900 44px ${FONT}`; c.fillText(num(e.value), W - 90, y + 40); c.textAlign = 'left'
    c.fillStyle = 'rgba(255,255,255,.1)'; rr(c, 90, y + 62, W - 180, 16, 8); c.fill()
    c.fillStyle = /^#|^rgb|^hsl/.test(e.color) ? e.color : LIME
    rr(c, 90, y + 62, Math.max(16, (W - 180) * Math.min(1, e.value / 100)), 16, 8); c.fill()
  })

  // титул
  const y0 = 1670
  c.fillStyle = LIME; rr(c, 90, y0 - 70, W - 180, 190, 40); c.fill()
  c.font = `110px ${FONT}`; c.fillStyle = INK; c.fillText(r.persona.icon, 130, y0 + 55)
  c.font = `900 56px ${FONT}`; c.fillText(fit(c, r.persona.title, W - 480), 280, y0 + 30)
  c.font = `600 32px ${FONT}`; c.fillStyle = 'rgba(16,17,20,.7)'; c.fillText('мой титул семестра', 280, y0 + 78)

  c.fillStyle = 'rgba(245,243,238,.4)'; c.font = `700 30px ${FONT}`; c.textAlign = 'center'
  c.fillText('БРС трекер', W / 2, 1880)

  return new Promise((ok, fail) => cv.toBlob((b) => (b ? ok(b) : fail(new Error('canvas'))), 'image/png'))
}

/** Отправляет картинку через системное меню «Поделиться», а если его нет, скачивает. */
export async function shareCard(r: Recap): Promise<'shared' | 'saved' | 'cancel'> {
  const blob = await renderCard(r)
  const file = new File([blob], 'itogi-semestra.png', { type: 'image/png' })
  if (navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: 'Итоги семестра' }); return 'shared' } catch (e: any) { if (e?.name === 'AbortError') return 'cancel' }
  }
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob); a.download = 'itogi-semestra.png'; a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 4000)
  return 'saved'
}
