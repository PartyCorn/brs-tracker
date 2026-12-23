<script setup lang="ts">
// Карточка события: название дисциплины её цветом, справа сколько осталось
import { CalendarRange, Flag, GraduationCap, Layers } from 'lucide-vue-next'
import { computed } from 'vue'
import { badge, windowBar, type EvItem } from '@/lib/events'
import { fmtRange, fmtShort } from '@/lib/dates'

const p = defineProps<{ item: EvItem; flags: boolean; showSubject?: boolean; day?: string | null }>()
defineEmits<{ open: [] }>()
const b = computed(() => {
  const x = badge(p.item), d = p.day, i = p.item
  if (!d || i.state !== 'open') return x
  const big = d === i.due ? 'срок' : d === i.flag ? 'мой план' : d === i.start ? 'старт' : 'конец'
  return { ...x, big, small: i.due && d !== i.due ? `сдать до ${fmtShort(i.due)}` : fmtShort(d) }
})
const bar = computed(() => windowBar(p.item))
const range = computed(() => fmtRange(p.item.start, p.item.end))
</script>

<template>
  <button class="ev" :class="[b.tone, { done: item.state === 'done' || item.state === 'missed' }]" :style="{ '--c': item.color }" @click="$emit('open')">
    <div class="main">
      <b class="title">{{ item.title }}</b>
      <span class="meta">
        <span v-if="showSubject" class="subj">{{ item.subject }}</span>
        <span v-if="range" class="m"><CalendarRange :size="12" />{{ range }}</span>
        <span v-if="flags && item.flag" class="m flag"><Flag :size="12" />{{ fmtShort(item.flag) }}</span>
        <span v-if="item.kind === 'ev'" class="m big"><GraduationCap :size="12" />контроль</span>
        <span v-else-if="item.prep === 'big' && item.state === 'open'" class="m big"><Layers :size="12" />большое</span>
        <span v-if="item.prep === 'class'" class="m"><GraduationCap :size="12" />на паре</span>
        <span v-if="item.points && item.points !== '–/0'" class="m">{{ item.points }}</span>
      </span>
      <span v-if="bar" class="line"><i :style="{ width: bar.fill * 100 + '%' }" /><Flag v-if="flags && bar.flag !== null" :size="11" class="fl" :style="{ left: bar.flag * 100 + '%' }" /></span>
    </div>
    <div class="cd"><b>{{ b.big }}</b><small>{{ b.small }}</small></div>
  </button>
</template>

<style scoped>
.ev { position: relative; display: flex; align-items: center; gap: .7rem; width: 100%; text-align: left; padding: .65rem .85rem; margin-bottom: .4rem; background: var(--surface); border: 1px solid var(--line); border-radius: .9rem; overflow: hidden; }
.ev:active { transform: scale(.985); }
.ev.done { opacity: .55; }
.main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: .15rem; }
.title { font-weight: 600; font-size: .95rem; line-height: 1.2; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meta { display: flex; flex-wrap: wrap; gap: .1rem .6rem; font-size: .72rem; color: var(--muted); }
.m { display: inline-flex; align-items: center; gap: .2rem; white-space: nowrap; }
.m.flag { color: var(--warn); } .m.big { color: var(--primary); }
.subj { color: color-mix(in srgb, var(--c) var(--ca), var(--fg)); font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.line { position: relative; display: block; height: .25rem; margin-top: .2rem; border-radius: .2rem; background: var(--surface-3); }
.line i { display: block; height: 100%; border-radius: .2rem; background: var(--c); }
.line .fl { position: absolute; top: -.45rem; margin-left: -.35rem; color: var(--warn); fill: var(--warn); }
.cd { flex: none; text-align: right; min-width: 4.2rem; line-height: 1.15; }
.cd b { display: block; font-size: 1.05rem; }
.cd small { font-size: .7rem; }
.warn .cd b { color: var(--warn); } .bad .cd b { color: var(--danger); } .info .cd b { color: var(--primary); } .ok .cd b { color: var(--ok); }
</style>
