<script setup lang="ts">
// Зачётная неделя и сессия: когда они, сколько осталось и какие задачи к ним привязаны.
// Лежит на главной и во вкладке заданий, отдельной вкладки не нужно.
import { CalendarClock, ChevronDown, ChevronRight, Pencil, Plus } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { fmtRel } from '@/lib/dates'
import { fmtSpan, PERIOD_NAMES, spanState } from '@/lib/periods'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { Period } from '@/types'

const data = useData()
const ui = useUi()
const open = ref(false)

const rows = computed(() =>
  (['credits', 'exams'] as const).map((kind) => {
    const a = data.periods[`${kind}_start`]
    const b = data.periods[`${kind}_end`]
    return {
      kind, a, b, name: PERIOD_NAMES[kind], span: fmtSpan(a, b), ...spanState(a, b),
      auto: data.periods[`${kind}_auto`],
      tasks: data.tasks.filter((t) => t.period === kind && !t.done).length,
    }
  }),
)
// дисциплины по виду контроля: сколько зачётов и экзаменов ждёт человека
const counts = computed(() => ({
  credits: data.subjects.filter((s) => s.kind !== 'ЭКЗ').length,
  exams: data.subjects.filter((s) => s.kind === 'ЭКЗ').length,
}))
const known = computed(() => rows.value.some((r) => r.a))
const items = computed(() => data.periods.items)
const addTask = (period: Period) => ui.open('taskForm', { period })
</script>

<template>
  <section v-if="data.viewing === null" class="pc card" :class="{ quiet: !known && !items.length }">
    <header class="top">
      <CalendarClock :size="19" class="ic" />
      <h3>Зачёты и сессия</h3>
      <button class="edit" aria-label="Изменить даты" @click="ui.open('periods')"><Pencil :size="16" /></button>
    </header>

    <p v-if="!known && !items.length" class="hint muted">
      Даты появятся сами, когда в расписании Пульса будут зачёты и экзамены. Можно задать их вручную.
      <button class="link" @click="ui.open('periods')">Задать даты</button>
    </p>

    <template v-else>
      <div v-for="r in rows" :key="r.kind" class="line" :class="[r.kind, r.state]">
        <i class="dot" />
        <div class="txt">
          <b>{{ r.name }}<span v-if="r.span"> · {{ r.span }}</span></b>
          <small>{{ r.text }}<template v-if="r.a && !r.auto"> · вручную</template><template v-if="counts[r.kind]"> · дисциплин: {{ counts[r.kind] }}</template></small>
        </div>
        <button class="add" :class="{ has: r.tasks }" :aria-label="`Задача: ${r.name}`" @click="addTask(r.kind)">
          <Plus :size="15" /><span>{{ r.tasks ? `${r.tasks} зад.` : 'Задача' }}</span>
        </button>
      </div>

      <button v-if="items.length" class="more" @click="open = !open">
        <component :is="open ? ChevronDown : ChevronRight" :size="16" />По дисциплинам ({{ items.length }})
      </button>
      <ul v-if="open" class="list">
        <li v-for="(i, n) in items" :key="n" :class="i.kind">
          <i class="dot" /><span class="nm">{{ i.name }}</span>
          <small>{{ i.kind === 'exams' ? 'экзамен' : 'зачёт' }}, {{ fmtRel(i.day) }}<template v-if="i.time"> {{ i.time }}</template></small>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.pc { padding: .75rem .9rem; margin-bottom: 1rem; overflow: visible; }
.top { display: flex; align-items: center; gap: .5rem; margin-bottom: .3rem; }
.top h3 { flex: 1; font-size: .95rem; font-weight: 700; margin: 0; }
.ic { color: var(--primary); }
.edit { width: 2rem; height: 2rem; border-radius: .6rem; display: grid; place-items: center; color: var(--muted); }
.edit:active { background: var(--surface-2); }
.hint { font-size: .85rem; line-height: 1.4; margin: .2rem 0 0; }
.link { color: var(--primary); font-weight: 600; margin-left: .3rem; }
.line { display: flex; align-items: center; gap: .65rem; padding: .5rem 0; }
.line + .line { border-top: 1px solid var(--line); }
.dot { width: .6rem; height: .6rem; border-radius: 50%; flex: none; background: var(--muted); }
.credits .dot { background: var(--warn); } .exams .dot { background: var(--danger); }
.past .dot, .none .dot { opacity: .35; }
.txt { flex: 1; min-width: 0; }
.txt b { display: block; font-weight: 600; font-size: .92rem; }
.txt small { color: var(--muted); font-size: .78rem; }
.now .txt small { color: var(--fg); }
.past .txt, .none .txt { opacity: .65; }
.add { display: inline-flex; align-items: center; gap: .2rem; padding: .35rem .65rem; border-radius: 99px; background: var(--surface-2); border: 1px solid var(--line); font-size: .78rem; font-weight: 600; color: var(--primary); white-space: nowrap; }
.add.has { background: color-mix(in srgb, var(--primary) 14%, transparent); border-color: transparent; }
.add:active { transform: scale(.95); }
.more { display: flex; align-items: center; gap: .25rem; margin-top: .25rem; padding: .35rem 0; color: var(--primary); font-weight: 600; font-size: .82rem; }
.list { list-style: none; margin: 0; padding: 0; }
.list li { display: flex; align-items: center; gap: .55rem; padding: .35rem 0; font-size: .85rem; }
.list .nm { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.list small { color: var(--muted); white-space: nowrap; }
.list .credits .dot { background: var(--warn); } .list .exams .dot { background: var(--danger); }
.quiet .top { margin-bottom: 0; }
</style>
