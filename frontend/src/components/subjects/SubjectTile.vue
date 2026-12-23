<script setup lang="ts">
import { CalendarClock, CircleCheck, Clock, Flame } from 'lucide-vue-next'
import { computed } from 'vue'
import { GOAL_LABEL, TOTAL } from '@/config'
import { r2, type Stats } from '@/lib/calc'
import { daysFromToday, fmtDue } from '@/lib/dates'
import { subjectColor } from '@/lib/events'
import { evChipText, evLeft, upcomingEvents } from '@/lib/subjectEvents'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { Subject } from '@/types'
import ScoreBar from './ScoreBar.vue'

const p = defineProps<{ subject: Subject; stats: Stats }>()
const ui = useUi()
const data = useData()
// цветом выделены только дисциплины, которым сейчас нужно внимание
const attn = computed(() => !p.stats.secured && (p.stats.hot || p.stats.tone === 'bad' || (!!p.stats.due && daysFromToday(p.stats.due) <= 3)))
// консультации, зачёты, курсовые и экзамены дисциплины: до двух ближайших, а если есть срок работы, то один
const hasDue = computed(() => !!p.stats.due && !p.stats.secured)
const evs = computed(() => upcomingEvents(data.eventsOf(p.subject.id), hasDue.value ? 1 : 2))
const dueTone = computed(() => {
  if (!p.stats.due) return ''
  const n = daysFromToday(p.stats.due)
  return n < 0 ? 'bad' : n <= 3 ? 'warn' : ''
})
</script>

<template>
  <button class="tile" :style="{ '--c': subjectColor(data.subjects, subject.id) }" :class="{ secured: stats.secured, attn }" @click="ui.open('subject', { id: subject.id })">
    <div class="top">
      <span class="chip">{{ subject.kind }}</span>
      <CircleCheck v-if="stats.secured" :size="20" class="ok" />
      <Flame v-else-if="stats.hot || stats.tone === 'bad'" :size="20" class="bad" />
    </div>
    <h3>{{ subject.name }}</h3>
    <div class="bottom">
      <div v-if="evs.length" class="evs">
        <span v-for="e in evs" :key="e.id" class="chip ev" :class="{ warn: evLeft(e) <= 3 }"><CalendarClock :size="11" />{{ evChipText(e) }}</span>
      </div>
      <span v-if="hasDue" class="chip" :class="dueTone"><Clock :size="12" />{{ fmtDue(stats.due!) }}</span>
      <template v-else-if="!evs.length">
        <span v-if="stats.examLeft" class="chip warn">{{ stats.examLeft }}</span>
        <span v-else class="chip" :class="{ ok: stats.secured }">{{ stats.secured ? 'Закрыта' : 'Сроков нет' }}</span>
      </template>
      <ScoreBar mini :subject="subject" :stats="stats" />
      <div class="nums"><b>{{ r2(stats.now) }}</b><small> из {{ TOTAL }} · цель {{ GOAL_LABEL[subject.goal] }}</small></div>
      <small v-if="stats.expected">с проверкой будет {{ r2(stats.now + stats.expected) }}</small>
    </div>
  </button>
</template>

<style scoped>
.tile { min-width: 0; display: flex; flex-direction: column; gap: .5rem; min-height: 10.5rem; padding: .9rem; text-align: left; background: var(--surface); border: 1px solid var(--line); border-radius: 1.2rem; transition: transform .1s; }
.tile.attn { background: color-mix(in srgb, var(--c) var(--tint), var(--surface)); border-color: color-mix(in srgb, var(--c) 34%, var(--surface)); }
.attn .top > .chip { background: color-mix(in srgb, var(--c) 22%, var(--surface)); color: color-mix(in srgb, var(--c) var(--ca), var(--fg)); font-weight: 700; }
.attn .bottom > .chip:not(.warn, .bad, .ok) { background: var(--surface); }
.tile.secured { opacity: .65; }
.top { display: flex; align-items: center; justify-content: space-between; }
h3 { font-size: 1rem; line-height: 1.25; flex: 1; overflow-wrap: anywhere; hyphens: auto; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.bottom { display: flex; flex-direction: column; gap: .55rem; align-items: flex-start; width: 100%; }
.evs { display: flex; flex-direction: column; align-items: flex-start; gap: .25rem; max-width: 100%; }
.chip.ev { font-size: .72rem; padding: .05rem .5rem; gap: .25rem; }
.bottom > .chip { max-width: 100%; overflow: hidden; text-overflow: ellipsis; }
.nums { font-size: .95rem; line-height: 1.2; }
.nums small { font-size: .72rem; }
</style>
