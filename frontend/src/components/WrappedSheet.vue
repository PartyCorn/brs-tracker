<script setup lang="ts">
import { Share2 } from 'lucide-vue-next'
import { computed, nextTick, onMounted, ref } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import CountUp from '@/components/wrapped/CountUp.vue'
import { fmtShort } from '@/lib/dates'
import { buildRecap, semesterLabel } from '@/lib/wrapped'
import { shareCard } from '@/lib/wrappedImage'
import { useAuth } from '@/stores/auth'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'

const data = useData()
const ui = useUi()
const auth = useAuth()

const r = computed(() => buildRecap({
  name: data.viewing !== null ? data.viewName : semesterLabel(),
  list: data.statsList, kms: data.kms, tasks: data.tasks, awards: auth.user?.party?.awards ?? [],
}))
const plural = (n: number, a: string, b: string, c: string) => (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c)
const pct = computed(() => (r.value.kms ? Math.round((r.value.done / r.value.kms) * 100) : 0))
const keys = computed(() => [
  'cover', 'done', 'points', 'rank',
  ...(r.value.best ? ['best'] : []),
  ...(r.value.hot ? ['hot'] : []),
  ...(r.value.tasks ? ['tasks'] : []),
  ...(r.value.graders.length ? ['graders'] : []),
  'awards', 'final',
])
const dots = computed(() => {
  const n = Math.min(r.value.kms, 56)
  const filled = r.value.kms ? Math.round((r.value.done / r.value.kms) * n) : 0
  return Array.from({ length: n }, (_, i) => i < filled)
})
const punch = computed(() => pct.value >= 90 ? 'Почти всё закрыто. Респект.' : pct.value >= 60 ? 'Большая часть позади.' : pct.value >= 30 ? 'Хороший ход, держи темп.' : 'Самое интересное впереди.')
const earned = computed(() => r.value.awards.filter((a) => a.got).length)
const gotPct = (v: number) => Math.max(4, Math.min(100, v))
const maxWeek = computed(() => Math.max(1, ...r.value.weeks.map((w) => w.n)))
const RING = 2 * Math.PI * 54
const taskShare = computed(() => (r.value.tasks ? r.value.tasksDone / r.value.tasks : 0))

// лента слайдов
const reel = ref<HTMLElement | null>(null)
const cur = ref(0)
let raf = 0
const sync = () => {
  cancelAnimationFrame(raf)
  raf = requestAnimationFrame(() => { const el = reel.value; if (el) cur.value = Math.round(el.scrollLeft / el.clientWidth) })
}
const go = (i: number) => reel.value?.scrollTo({ left: Math.max(0, Math.min(keys.value.length - 1, i)) * reel.value.clientWidth, behavior: 'smooth' })
function tap(e: MouseEvent) {
  if ((e.target as HTMLElement).closest('button')) return
  const el = reel.value!
  const x = e.clientX - el.getBoundingClientRect().left
  go(cur.value + (x < el.clientWidth * 0.3 ? -1 : 1))
}
onMounted(() => nextTick(() => reel.value?.focus({ preventScroll: true })))

const busy = ref(false)
async function share() {
  busy.value = true
  try {
    const res = await shareCard(r.value)
    if (res === 'saved') ui.toast('Картинка сохранена')
  } catch { ui.toast('Не получилось собрать картинку', undefined, true) } finally { busy.value = false }
}
</script>

<template>
  <BottomSheet title="Итоги семестра" @close="ui.close()">
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <div class="wrap nodrag">
      <div class="prog" aria-hidden="true"><i v-for="(_, i) in keys" :key="i" :class="{ on: i <= cur }" /></div>
      <div ref="reel" class="reel" tabindex="0" @scroll.passive="sync" @click="tap" @keydown.right.prevent="go(cur + 1)" @keydown.left.prevent="go(cur - 1)">
        <article v-for="(k, i) in keys" :key="k" class="slide" :class="[k, { on: i === cur }]">
          <!-- обложка -->
          <template v-if="k === 'cover'">
            <p class="eyebrow rise" style="--i: 0">БРС · итоги</p>
            <h2 class="mega rise" style="--i: 1">Итоги<br>семестра</h2>
            <p class="sub rise" style="--i: 2">{{ r.name }}</p>
            <div class="trio rise" style="--i: 3">
              <div><b>{{ r.subjects }}</b><span>дисциплин</span></div>
              <div><b>{{ r.kms }}</b><span>КМ</span></div>
              <div><b>{{ r.tasks }}</b><span>задач</span></div>
            </div>
            <p class="hint rise" style="--i: 4">листай или тапай →</p>
          </template>

          <!-- сдано -->
          <template v-else-if="k === 'done'">
            <p class="eyebrow rise" style="--i: 0">Сдано</p>
            <div class="hero rise" style="--i: 1"><CountUp :to="r.done" :active="i === cur" /></div>
            <p class="sub rise" style="--i: 2">КМ из {{ r.kms }}</p>
            <div class="dots rise" style="--i: 3"><span v-for="(f, j) in dots" :key="j" :class="{ f }" :style="{ '--d': j * 22 + 600 + 'ms' }" /></div>
            <p class="line rise" style="--i: 4">{{ punch }}</p>
          </template>

          <!-- баллы -->
          <template v-else-if="k === 'points'">
            <p class="eyebrow rise" style="--i: 0">Набрано баллов</p>
            <div class="hero rise" style="--i: 1"><CountUp :to="r.points" :dec="1" :active="i === cur" /></div>
            <p class="sub rise" style="--i: 2">по {{ r.subjects }} дисциплинам, в среднем {{ r.avg.toLocaleString('ru') }} на каждую</p>
            <div class="stack rise" style="--i: 3"><span v-for="e in r.rank" :key="e.name" :style="{ flexGrow: Math.max(0.5, e.value), background: e.color }" :title="e.name" /></div>
            <p class="line rise" style="--i: 4">Каждый цвет это одна дисциплина</p>
          </template>

          <!-- рейтинг -->
          <template v-else-if="k === 'rank'">
            <p class="eyebrow rise" style="--i: 0">Рейтинг дисциплин</p>
            <ol class="rank">
              <li v-for="(e, j) in r.rank.slice(0, 6)" :key="e.name" class="rise" :style="{ '--i': j + 1 }">
                <span class="n">{{ j + 1 }}</span>
                <div><b>{{ e.name }}</b><i class="bar"><u :style="{ width: gotPct(e.value) + '%', background: e.color, '--d': j * 90 + 500 + 'ms' }" /></i></div>
                <em>{{ e.value.toLocaleString('ru') }}</em>
              </li>
            </ol>
            <p v-if="r.rank.length > 1" class="line rise" style="--i: 8">Лучшая: {{ r.rank[0].name }}. Подтянуть: {{ r.rank[r.rank.length - 1].name }}.</p>
          </template>

          <!-- лучшая работа -->
          <template v-else-if="k === 'best' && r.best">
            <p class="eyebrow rise" style="--i: 0">Лучшая работа</p>
            <div class="hero rise" style="--i: 1">{{ r.best.km.got }}<small>/{{ r.best.km.max_points }}</small></div>
            <p class="sub rise" style="--i: 2">{{ r.best.km.title }}<br><span class="dim">{{ r.best.subject }}</span></p>
            <p class="line rise" style="--i: 3">{{ r.perfect ? `Максимум за КМ: ${r.perfect} ${plural(r.perfect, 'раз', 'раза', 'раз')}` : 'Пока без максимума, но близко' }}</p>
          </template>

          <!-- жаркая неделя -->
          <template v-else-if="k === 'hot' && r.hot">
            <p class="eyebrow rise" style="--i: 0">Самая жаркая неделя</p>
            <div class="hero rise" style="--i: 1">{{ r.hot.n }}</div>
            <p class="sub rise" style="--i: 2">{{ plural(r.hot.n, 'срок', 'срока', 'сроков') }} за неделю, {{ r.hot.label }}</p>
            <div class="weeks rise" style="--i: 3"><span v-for="(w, j) in r.weeks" :key="w.start" :class="{ hot: j === r.hot.index }" :style="{ height: Math.max(6, (w.n / maxWeek) * 100) + '%', '--d': j * 35 + 500 + 'ms' }" :title="fmtShort(w.start)" /></div>
            <p class="line rise" style="--i: 4">Выжил. Остальные недели были проще.</p>
          </template>

          <!-- задачи -->
          <template v-else-if="k === 'tasks'">
            <p class="eyebrow rise" style="--i: 0">Задачи</p>
            <div class="ring rise" style="--i: 1">
              <svg viewBox="0 0 120 120"><circle cx="60" cy="60" r="54" class="bg" /><circle cx="60" cy="60" r="54" class="fg" :style="{ strokeDasharray: RING, '--off': RING * (1 - taskShare) }" /></svg>
              <div class="hero mid"><CountUp :to="r.tasksDone" :active="i === cur" /></div>
            </div>
            <p class="sub rise" style="--i: 2">вычеркнуто из {{ r.tasks }}</p>
            <p v-if="r.starDone" class="line rise" style="--i: 3">⭐ Важных закрыто: {{ r.starDone }}</p>
          </template>

          <!-- кто оценивал -->
          <template v-else-if="k === 'graders'">
            <p class="eyebrow rise" style="--i: 0">Кто оценивал</p>
            <div class="name rise" style="--i: 1">{{ r.graders[0].name }}</div>
            <p class="sub rise" style="--i: 2">оценил(а) {{ r.graders[0].n }} твоих работ. Больше всех.</p>
            <ol v-if="r.graders.length > 1" class="lead rise" style="--i: 3"><li v-for="g in r.graders.slice(1)" :key="g.name"><span>{{ g.name }}</span><b>{{ g.n }}</b></li></ol>
          </template>

          <!-- достижения -->
          <template v-else-if="k === 'awards'">
            <p class="eyebrow rise" style="--i: 0">Достижения</p>
            <div class="hero rise" style="--i: 1"><CountUp :to="earned" :active="i === cur" /><small>/{{ r.awards.length }}</small></div>
            <div class="medals rise" style="--i: 2"><span v-for="(a, j) in r.awards" :key="j" :class="{ got: a.got }" :title="a.name">{{ a.icon }}</span></div>
            <p class="line rise" style="--i: 3">Яркие уже твои, тусклые ещё ждут</p>
          </template>

          <!-- финал -->
          <template v-else>
            <p class="eyebrow rise" style="--i: 0">Твой титул</p>
            <div class="emoji rise" style="--i: 1">{{ r.persona.icon }}</div>
            <h2 class="title rise" style="--i: 2">{{ r.persona.title }}</h2>
            <p class="sub rise" style="--i: 3">{{ r.persona.text }}</p>
            <button class="share rise" style="--i: 4" :disabled="busy" @click="share"><Share2 :size="18" />{{ busy ? 'Рисую…' : 'Поделиться картинкой' }}</button>
          </template>
          <small class="count">{{ i + 1 }} / {{ keys.length }}</small>
        </article>
      </div>
    </div>
  </BottomSheet>
</template>

<style scoped>
.wrap { position: relative; margin-top: .6rem; }
.prog { position: absolute; z-index: 3; top: .7rem; left: 1rem; right: 1rem; display: flex; gap: .25rem; pointer-events: none; }
.prog i { flex: 1; height: 3px; border-radius: 3px; background: color-mix(in srgb, var(--fg) 22%, transparent); mix-blend-mode: normal; transition: background .3s; }
.prog i.on { background: var(--ac); }
.reel { display: flex; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: none; border-radius: 1.6rem; outline: none; height: min(74dvh, 640px); }
.reel::-webkit-scrollbar { display: none; }

.slide { --bg: #101114; --fg: #f5f3ee; --ac: #d7ff3a; --dim: color-mix(in srgb, var(--fg) 58%, transparent);
  container-type: inline-size; position: relative; flex: 0 0 100%; scroll-snap-align: center; scroll-snap-stop: always; overflow: hidden;
  display: flex; flex-direction: column; justify-content: center; gap: 4cqw; padding: 11cqw 8cqw 9cqw; background: var(--bg); color: var(--fg);
  font-family: 'SF Pro Display', Inter, 'Helvetica Neue', Arial, system-ui, sans-serif; cursor: pointer; user-select: none; }
.slide.done { --bg: #2d4bff; --fg: #f5f3ee; --ac: #ffd23a; }
.slide.points { --bg: #f4efe4; --fg: #101114; --ac: #ff5b3a; }
.slide.rank { --bg: #17181d; --ac: #d7ff3a; }
.slide.best { --bg: #d7ff3a; --fg: #101114; --ac: #101114; }
.slide.hot { --bg: #ff5b3a; --fg: #101114; --ac: #101114; }
.slide.tasks { --bg: #7a5cff; --fg: #f5f3ee; --ac: #d7ff3a; }
.slide.graders { --bg: #101114; --ac: #ff5b3a; }
.slide.awards { --bg: #f4efe4; --fg: #101114; --ac: #2d4bff; }
.slide.final { --bg: #d7ff3a; --fg: #101114; --ac: #101114; }

.eyebrow { font-size: 3.4cqw; font-weight: 800; letter-spacing: .22em; text-transform: uppercase; color: var(--ac); }
.mega { font-size: 17cqw; line-height: .9; font-weight: 900; letter-spacing: -.05em; text-transform: uppercase; color: var(--ac); }
.hero { font-size: 36cqw; line-height: .85; font-weight: 900; letter-spacing: -.06em; color: var(--ac); }
.hero small { font-size: 12cqw; letter-spacing: -.03em; opacity: .55; margin-left: 1cqw; }
.hero.mid { position: absolute; inset: 0; display: grid; place-items: center; font-size: 22cqw; }
.sub { font-size: 5.4cqw; line-height: 1.25; font-weight: 700; }
.dim { color: var(--dim); font-weight: 600; }
.line { font-size: 4.2cqw; color: var(--dim); font-weight: 600; line-height: 1.35; }
.hint { position: absolute; bottom: 9cqw; left: 8cqw; font-size: 3.6cqw; color: var(--dim); font-weight: 600; }
.count { position: absolute; right: 6cqw; bottom: 5cqw; font-size: 3cqw; color: var(--dim); font-weight: 700; }
.cover .count, .final .count { display: none; }

.trio { display: flex; gap: 7cqw; margin-top: 2cqw; }
.trio b { display: block; font-size: 9cqw; font-weight: 900; letter-spacing: -.03em; }
.trio span { font-size: 3.4cqw; color: var(--dim); font-weight: 600; }

.dots { display: flex; flex-wrap: wrap; gap: 1.6cqw; }
.dots span { width: 4.6cqw; height: 4.6cqw; border-radius: 50%; border: .5cqw solid color-mix(in srgb, var(--fg) 40%, transparent); }
.dots span.f { background: var(--ac); border-color: var(--ac); }
.slide:not(.on) .dots span.f { background: transparent; border-color: color-mix(in srgb, var(--fg) 40%, transparent); }
.slide.on .dots span.f { transition: background .35s var(--d), border-color .35s var(--d); }

.stack { display: flex; gap: 1cqw; height: 13cqw; }
.stack span { border-radius: 2.5cqw; min-width: 3cqw; transform-origin: left; }
.slide.on .stack span { animation: grow .9s .5s cubic-bezier(.2, .8, .2, 1) both; }

.rank { list-style: none; display: grid; gap: 4.2cqw; margin: 1cqw 0; }
.rank li { display: grid; grid-template-columns: 7cqw 1fr auto; gap: 3cqw; align-items: center; }
.rank .n { font-size: 5cqw; font-weight: 900; color: var(--ac); }
.rank b { display: block; font-size: 4.2cqw; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank em { font-style: normal; font-size: 5.2cqw; font-weight: 900; letter-spacing: -.02em; }
.bar { display: block; height: 1.8cqw; margin-top: 1.6cqw; border-radius: 99px; background: color-mix(in srgb, var(--fg) 14%, transparent); overflow: hidden; }
.bar u { display: block; height: 100%; border-radius: 99px; transform-origin: left; }
.slide.on .bar u { animation: grow .9s var(--d) cubic-bezier(.2, .8, .2, 1) both; }
.slide:not(.on) .bar u { transform: scaleX(0); }

.weeks { display: flex; align-items: flex-end; gap: 1.4cqw; height: 24cqw; }
.weeks span { flex: 1; border-radius: 1.4cqw 1.4cqw 0 0; background: color-mix(in srgb, var(--fg) 30%, transparent); transform-origin: bottom; }
.weeks span.hot { background: var(--fg); }
.slide.on .weeks span { animation: up .7s var(--d) cubic-bezier(.2, .8, .2, 1) both; }
.slide:not(.on) .weeks span { transform: scaleY(0); }

.ring { position: relative; width: 56cqw; aspect-ratio: 1; align-self: center; }
.ring svg { width: 100%; height: 100%; transform: rotate(-90deg); }
.ring circle { fill: none; stroke-width: 9; }
.ring .bg { stroke: color-mix(in srgb, var(--fg) 18%, transparent); }
.ring .fg { stroke: var(--ac); stroke-linecap: round; stroke-dashoffset: 340; transition: stroke-dashoffset 1.3s .4s cubic-bezier(.2, .8, .2, 1); }
.slide.on .ring .fg { stroke-dashoffset: var(--off); }
.tasks .sub, .tasks .line { text-align: center; }

.name { font-size: 11cqw; line-height: .95; font-weight: 900; letter-spacing: -.04em; color: var(--ac); word-break: break-word; }
.lead { list-style: none; display: grid; gap: 2cqw; }
.lead li { display: flex; justify-content: space-between; font-size: 4.4cqw; font-weight: 700; padding-top: 2cqw; border-top: .4cqw solid color-mix(in srgb, var(--fg) 16%, transparent); }

.medals { display: flex; flex-wrap: wrap; gap: 1.8cqw; }
.medals span { width: 9cqw; height: 9cqw; display: grid; place-items: center; font-size: 6cqw; border-radius: 50%; opacity: .16; filter: grayscale(1); }
.medals span.got { opacity: 1; filter: none; background: color-mix(in srgb, var(--fg) 8%, transparent); }

.emoji { font-size: 30cqw; line-height: 1; }
.title { font-size: 12cqw; line-height: .95; font-weight: 900; letter-spacing: -.045em; }
.share { display: inline-flex; align-items: center; gap: 2.4cqw; align-self: flex-start; margin-top: 2cqw; padding: 3.8cqw 6cqw; border-radius: 99px; background: var(--fg); color: var(--bg); font-size: 4.2cqw; font-weight: 800; cursor: pointer; }
.share:disabled { opacity: .6; }

/* появление: слайд оживает, когда на него переходят */
.slide:not(.on) .rise { opacity: 0; }
.slide.on .rise { animation: rise .75s calc(var(--i) * 90ms + 80ms) cubic-bezier(.2, .8, .2, 1) both; }
@keyframes rise { from { opacity: 0; transform: translateY(5cqw); } to { opacity: 1; transform: none; } }
@keyframes grow { from { transform: scaleX(0); } to { transform: none; } }
@keyframes up { from { transform: scaleY(0); } to { transform: none; } }
@media (prefers-reduced-motion: reduce) { .slide .rise, .slide .stack span, .slide .bar u, .slide .weeks span { animation: none !important; opacity: 1 !important; transform: none !important; } .slide .ring .fg { transition: none; } }
</style>
