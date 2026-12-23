<script setup lang="ts">
// Тематические эффекты: спокойные частицы с глубиной. Они не ловят нажатия, реагируют на прокрутку
// и смену вкладок (ближние сдвигаются сильнее дальних), поэтому чувствуются как часть пространства.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { activeFx, type Fx } from '@/lib/seasonal'
import { useUi } from '@/stores/ui'

interface P { x: number; y: number; vx: number; vy: number; r: number; a: number; ph: number; rot: number; vr: number; c: string; z: number; k: 'main' | 'bat' | 'ember'; wait: number }

const ui = useUi()
const cv = ref<HTMLCanvasElement | null>(null)
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches
const rnd = (a: number, b: number) => a + Math.random() * (b - a)
const pick = <T,>(l: T[]) => l[Math.floor(Math.random() * l.length)]
const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v))
const COUNT: Record<Fx, number> = { winter: 26, newyear: 26, valentine: 7, spring: 10, summer: 9, autumn: 10, halloween: 6, rain: 34 }
const SOFT = 0.55 // общая прозрачность: эффект должен оставаться фоном
const COLORS: Partial<Record<Fx, string[]>> = {
  valentine: ['#ff5d8f', '#ff8fb1', '#ff3b6b'], spring: ['#ffd1dc', '#ffb7c5', '#fff0f3'],
  summer: ['#e8ff7a', '#ffe27a'], autumn: ['#e8590c', '#f59f00', '#c92a2a', '#a35a1b', '#d9822b'],
}

let w = 0
let h = 0
let dpr = 1
let ps: P[] = []
let raf = 0
let last = 0
let sv = 0 // импульс от прокрутки по вертикали
let wx = 0 // порыв ветра при смене вкладки

function spawn(fx: Fx, k: P['k'], init: boolean): P {
  const z = rnd(.35, 1) // «расстояние»: чем больше z, тем ближе, крупнее и подвижнее частица
  const p: P = { x: rnd(0, w), y: init ? rnd(0, h) : -12, vx: 0, vy: 0, r: 2, a: 1, ph: rnd(0, 6.28), rot: rnd(0, 6.28), vr: rnd(-.03, .03), c: '#fff', z, k, wait: 0 }
  if (k === 'bat') { const left = Math.random() < .5; p.z = .8; p.x = left ? -50 : w + 50; p.y = rnd(h * .08, h * .5); p.vx = (left ? 1 : -1) * rnd(.6, 1.2); p.r = rnd(14, 20); p.wait = init ? rnd(0, 500) : rnd(300, 1100); return p }
  if (k === 'ember') { p.y = init ? rnd(0, h) : h + 10; p.vy = -rnd(.2, .5) * z; p.vx = rnd(-.1, .1); p.r = rnd(.8, 1.8) * z + .4; p.a = rnd(.25, .5); p.c = pick(['#ff9d2e', '#ff7a1a', '#ffc15e']); return p }
  switch (fx) {
    case 'winter': case 'newyear': p.r = 0.8 + z * 1.8; p.vy = .25 + z * .55; p.vx = rnd(-.1, .1); p.a = .35 + z * .4; break
    case 'valentine': p.y = init ? rnd(0, h) : h + 20; p.vy = -(.25 + z * .5); p.r = 5 + z * 8; p.a = .25 + z * .25; p.c = pick(COLORS.valentine!); break
    case 'spring': p.r = 2.5 + z * 3.2; p.vy = .35 + z * .6; p.vx = rnd(.1, .5); p.a = .45 + z * .35; p.c = pick(COLORS.spring!); break
    case 'summer': p.y = rnd(0, h); p.r = 1.5 + z * 2.2; p.vx = rnd(-.15, .15); p.vy = rnd(-.15, .15); p.c = pick(COLORS.summer!); break
    case 'autumn': p.r = 4 + z * 5; p.vy = .35 + z * .8; p.vx = rnd(-.2, .3); p.a = .5 + z * .35; p.c = pick(COLORS.autumn!); break
    case 'rain': p.r = 8 + z * 14; p.vy = 5 + z * 9; p.vx = -1.2 - z; p.a = .08 + z * .18; break
  }
  return p
}
function resetAll() {
  const fx = activeFx.value
  if (!fx) { ps = []; return }
  const scale = Math.min(1, (w * h) / (390 * 844))
  const n = Math.max(3, Math.round(COUNT[fx] * scale))
  ps = fx === 'halloween'
    ? [...Array.from({ length: Math.max(1, Math.round(2 * scale)) }, () => spawn(fx, 'bat', true)), ...Array.from({ length: n }, () => spawn(fx, 'ember', true))]
    : Array.from({ length: n }, () => spawn(fx, 'main', true))
}
function heart(c: CanvasRenderingContext2D, x: number, y: number, s: number) {
  const t = s / 2
  c.beginPath(); c.moveTo(x, y + t * .7)
  c.bezierCurveTo(x + t * 1.2, y - t * .2, x + t * .6, y - t * 1.2, x, y - t * .5)
  c.bezierCurveTo(x - t * .6, y - t * 1.2, x - t * 1.2, y - t * .2, x, y + t * .7)
  c.fill()
}
function bat(c: CanvasRenderingContext2D, p: P) {
  const f = Math.sin(p.ph * 6)
  const s = p.r
  const wing = () => {
    c.beginPath(); c.moveTo(0, -s * .05)
    c.quadraticCurveTo(s * .5, -s * (.5 + .3 * f), s, -s * (.1 + .4 * f))
    c.quadraticCurveTo(s * .75, s * .05, s * .6, s * .2)
    c.quadraticCurveTo(s * .4, s * .05, s * .25, s * .3)
    c.quadraticCurveTo(s * .1, s * .15, 0, s * .3)
    c.fill()
  }
  c.save(); c.translate(p.x, p.y); c.scale(p.vx < 0 ? -1 : 1, 1)
  wing(); c.scale(-1, 1); wing()
  c.beginPath(); c.ellipse(0, s * .08, s * .13, s * .26, 0, 0, 6.28); c.fill()
  c.restore()
}

function frame(t: number) {
  raf = requestAnimationFrame(frame)
  const dt = t - last
  if (dt < 24) return // около 40 кадров в секунду: хватает и бережёт батарею
  last = t
  const k = Math.min(3, dt / 16.7)
  const fx = activeFx.value
  const c = cv.value?.getContext('2d')
  if (!c || !fx) return
  const wind = wx
  const push = sv
  sv *= Math.pow(.88, k); wx *= Math.pow(.94, k)
  if (Math.abs(sv) < .01) sv = 0
  if (Math.abs(wx) < .01) wx = 0
  c.setTransform(dpr, 0, 0, dpr, 0, 0)
  c.clearRect(0, 0, w, h)
  const light = document.documentElement.dataset.theme === 'light'
  for (const p of ps) {
    p.ph += .02 * k
    // реакция на прокрутку и порыв: ближние частицы сдвигаются сильнее дальних
    p.x += wind * p.z * k + Math.sin(p.ph * 2) * push * .06 * p.z * k
    p.y += push * p.z * k
    if (p.k === 'bat') {
      if (p.wait > 0) { p.wait -= k; continue }
      p.x += p.vx * k; p.y += Math.sin(p.ph * 3) * .6 * k
      c.globalAlpha = SOFT + .15; c.fillStyle = light ? 'rgba(43,36,51,.8)' : 'rgba(150,130,185,.7)'
      bat(c, p); c.globalAlpha = 1
      if (p.x < -70 || p.x > w + 70) Object.assign(p, spawn(fx, 'bat', false))
      continue
    }
    if (p.k === 'ember') {
      p.x += p.vx * k + Math.sin(p.ph * 2) * .15; p.y += p.vy * k
      c.globalAlpha = p.a * SOFT * (.6 + .4 * Math.sin(p.ph * 5)) * 1.6; c.fillStyle = p.c
      c.beginPath(); c.arc(p.x, p.y, p.r, 0, 6.28); c.fill(); c.globalAlpha = 1
      if (p.y < -10) Object.assign(p, spawn(fx, 'ember', false))
      continue
    }
    switch (fx) {
      case 'winter': case 'newyear':
        p.x += (p.vx + Math.sin(p.ph) * .25 * p.z) * k; p.y += p.vy * k
        c.globalAlpha = p.a * SOFT; c.fillStyle = light ? '#ffffff' : '#f4f8ff'
        if (light) { c.shadowColor = 'rgba(90,130,190,.5)'; c.shadowBlur = 3 }
        c.beginPath(); c.arc(p.x, p.y, p.r, 0, 6.28); c.fill(); c.shadowBlur = 0; c.globalAlpha = 1
        break
      case 'valentine':
        p.x += Math.sin(p.ph) * .4 * k; p.y += p.vy * k
        c.globalAlpha = p.a * SOFT * Math.min(1, p.y / (h * .3)); c.fillStyle = p.c; heart(c, p.x, p.y, p.r); c.globalAlpha = 1
        break
      case 'spring': case 'autumn':
        p.x += (p.vx + Math.sin(p.ph) * .45 * p.z) * k; p.y += p.vy * k; p.rot += p.vr * k
        c.save(); c.translate(p.x, p.y); c.rotate(p.rot); c.globalAlpha = p.a * SOFT; c.fillStyle = p.c
        c.beginPath(); c.ellipse(0, 0, p.r, p.r * (fx === 'spring' ? .6 : .5), 0, 0, 6.28); c.fill()
        c.restore(); c.globalAlpha = 1
        break
      case 'summer': {
        p.x += (p.vx + Math.sin(p.ph * .7) * .15) * k; p.y += (p.vy + Math.cos(p.ph * .6) * .15) * k
        const g = c.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r * 4)
        g.addColorStop(0, p.c); g.addColorStop(1, 'rgba(255,230,120,0)')
        c.globalAlpha = (.2 + .45 * (.5 + .5 * Math.sin(p.ph * 2.4))) * (light ? .8 : 1) * SOFT * 1.4
        c.fillStyle = g; c.beginPath(); c.arc(p.x, p.y, p.r * 4, 0, 6.28); c.fill(); c.globalAlpha = 1
        break
      }
      case 'rain': {
        const vx = p.vx + wind * p.z
        p.x += p.vx * k; p.y += p.vy * k
        c.globalAlpha = p.a; c.strokeStyle = light ? '#5b7aa8' : '#a9c1e6'; c.lineWidth = .6 + p.z * .6
        c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x + vx * 1.4, p.y - p.r); c.stroke(); c.globalAlpha = 1
        break
      }
    }
    // частицы возвращаются с другой стороны, если их унесло прокруткой или ветром
    const rising = fx === 'valentine'
    if (fx === 'summer') {
      if (p.x < -20 || p.x > w + 20 || p.y < -20 || p.y > h + 20) { p.x = rnd(0, w); p.y = rnd(0, h) }
    } else if (p.x < -30 || p.x > w + 30) {
      Object.assign(p, spawn(fx, 'main', false)); if (rising) p.y = h + 20
    } else if (rising ? p.y < -20 : p.y > h + 14) {
      Object.assign(p, spawn(fx, 'main', false)); if (rising) p.y = h + 20
    } else if (rising ? p.y > h + 60 : p.y < -40) {
      p.y = rising ? -10 : h + 10; p.x = rnd(0, w)
    }
  }
}

// прокрутка любого окна или шторки даёт импульс; размер берём по сдвигу scrollTop
const seen = new WeakMap<object, number>()
function onScroll(e: Event) {
  const t = e.target as Document | HTMLElement
  const el = (t === document ? document.scrollingElement : t) as HTMLElement | null
  if (!el || el.scrollTop === undefined) return
  const prev = seen.get(el) ?? el.scrollTop
  seen.set(el, el.scrollTop)
  sv = clamp(sv - clamp(el.scrollTop - prev, -90, 90) * .28, -14, 14)
}
const ORDER = ['subjects', 'tasks', 'events']
// порыв против движения; чем ближе вкладки, тем он слабее: соседняя даёт половину, крайняя через одну полную силу
watch(() => ui.tab, (n, o) => {
  const step = ORDER.indexOf(n) - ORDER.indexOf(o)
  wx = clamp(wx - Math.sign(step) * 6 * Math.abs(step) / (ORDER.length - 1), -9, 9)
})

function size() {
  w = innerWidth; h = innerHeight; dpr = Math.min(2, devicePixelRatio || 1)
  const el = cv.value
  if (el) { el.width = Math.round(w * dpr); el.height = Math.round(h * dpr) }
  resetAll()
}
const start = () => { cancelAnimationFrame(raf); if (!reduce && activeFx.value && !document.hidden) raf = requestAnimationFrame(frame) }
const onVis = () => start()
onMounted(() => {
  size(); start()
  addEventListener('resize', size); document.addEventListener('visibilitychange', onVis)
  addEventListener('scroll', onScroll, { capture: true, passive: true })
})
// слой появляется и исчезает вместе с темой, поэтому размеры берём после перерисовки
watch(activeFx, () => nextTick(() => { size(); start() }))
onBeforeUnmount(() => { cancelAnimationFrame(raf); removeEventListener('resize', size); removeEventListener('scroll', onScroll, true); document.removeEventListener('visibilitychange', onVis) })
</script>

<template>
  <div v-if="activeFx" class="fx" :class="activeFx" aria-hidden="true">
    <div class="tint" />
    <canvas ref="cv" />
    <div v-if="activeFx === 'newyear'" class="garland"><i v-for="n in 9" :key="n" :style="{ '--n': n }" /></div>
  </div>
</template>

<style scoped>
.fx { position: fixed; inset: 0; z-index: 60; pointer-events: none; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
.tint { position: absolute; inset: 0; }
.winter .tint, .newyear .tint { background: linear-gradient(180deg, rgba(235, 244, 255, .045), rgba(255, 255, 255, 0) 35%, rgba(235, 244, 255, .06)); }
.valentine .tint { background: radial-gradient(120% 60% at 50% 100%, rgba(255, 110, 150, .055), transparent 70%); }
.spring .tint { background: linear-gradient(180deg, rgba(255, 190, 210, .035), transparent 45%, rgba(150, 220, 150, .03)); }
.summer .tint { background: radial-gradient(120% 70% at 85% 0%, rgba(255, 210, 100, .055), transparent 70%); }
.autumn .tint { background: linear-gradient(180deg, transparent 50%, rgba(255, 140, 40, .04)); }
.halloween .tint { background: radial-gradient(120% 60% at 50% 100%, rgba(255, 106, 0, .08), transparent 70%), linear-gradient(180deg, rgba(120, 60, 200, .04), transparent 40%); }
.rain .tint { background: linear-gradient(180deg, rgba(110, 140, 180, .06), rgba(110, 140, 180, .025)); }
:root[data-theme='light'] .winter .tint, :root[data-theme='light'] .newyear .tint { background: linear-gradient(180deg, rgba(150, 185, 235, .08), transparent 40%, rgba(150, 185, 235, .09)); }
.garland { position: absolute; top: env(safe-area-inset-top, 0px); left: 0; right: 0; display: flex; justify-content: space-around; }
.garland i { width: .5rem; height: .65rem; margin-top: calc(var(--n) % 2 * .25rem); border-radius: 0 0 50% 50%; background: var(--c, #ff4d4d); box-shadow: 0 0 .5rem var(--c, #ff4d4d); animation: twinkle 2.4s ease-in-out infinite; animation-delay: calc(var(--n) * -.35s); }
.garland i:nth-child(3n) { --c: #ffd23a; } .garland i:nth-child(3n + 1) { --c: #4dd2ff; } .garland i:nth-child(3n + 2) { --c: #5be37d; }
@keyframes twinkle { 50% { opacity: .35; } }
@media (prefers-reduced-motion: reduce) { .garland i { animation: none; } }
</style>
