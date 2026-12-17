<script setup lang="ts">
import { ChevronDown, ChevronRight, ArrowUpDown, Plus } from 'lucide-vue-next'
import { computed } from 'vue'
import ArchiveBanner from '@/components/ArchiveBanner.vue'
import BellButton from '@/components/BellButton.vue'
import TaskRow from '@/components/tasks/TaskRow.vue'
import { cmpDate } from '@/lib/calc'
import { daysFromToday } from '@/lib/dates'
import { useData } from '@/stores/data'
import { persisted } from '@/lib/persist'
import { useUi } from '@/stores/ui'
import type { Task } from '@/types'

const data = useData()
const ui = useUi()
// сортировка и «Завершено» запоминаются между заходами
const prefs = persisted('brs.tasks', { sort: 'imp', showDone: false })
const sort = computed(() => (prefs.sort === 'due' ? 'due' : 'imp'))
const SORTS = { imp: 'по важности', due: 'по сроку' }

const active = computed(() => data.tasks.filter((t) => !t.done))
const finished = computed(() => data.tasks.filter((t) => t.done))
const overdue = (t: Task) => !!t.deadline && daysFromToday(t.deadline) < 0

const byImportance = computed(() =>
  [...active.value].sort((a, b) =>
    Number(b.star) - Number(a.star) || Number(overdue(b)) - Number(overdue(a)) ||
    (data.rank.get(a.subject_id ?? -1) ?? 99) - (data.rank.get(b.subject_id ?? -1) ?? 99) || cmpDate(a.deadline, b.deadline)),
)
const bucket = (t: Task) => {
  if (!t.deadline) return 5
  const n = daysFromToday(t.deadline)
  return n < 0 ? 0 : n === 0 ? 1 : n === 1 ? 2 : n <= 7 ? 3 : 4
}
const NAMES = ['Просрочено', 'Сегодня', 'Завтра', 'Ближайшие 7 дней', 'Позже', 'Без срока']
const buckets = computed(() =>
  NAMES.map((name, i) => ({ name, items: active.value.filter((t) => bucket(t) === i).sort((a, b) => cmpDate(a.deadline, b.deadline)) })).filter((b) => b.items.length),
)

function chooseSort() {
  ui.open('picker', {
    title: 'Сортировка',
    options: [{ value: 'imp', label: 'По важности', hint: 'сначала важные, затем просроченные и по дисциплинам' }, { value: 'due', label: 'По сроку', hint: 'группы: просрочено, сегодня, завтра, ближайшие 7 дней, позже' }],
    value: sort.value,
    pick: (v: string | number | null) => { prefs.sort = v === 'due' ? 'due' : 'imp'; ui.close() },
  })
}
</script>

<template>
  <div class="page">
    <header class="page-head"><h1 class="title">Задания<span class="count">{{ active.length }}</span></h1><BellButton /></header>
    <ArchiveBanner />
    <button class="sortbar" @click="chooseSort"><ArrowUpDown :size="16" />Сортировка {{ SORTS[sort] }}</button>
    <template v-if="sort === 'imp'"><TaskRow v-for="t in byImportance" :key="t.id" :task="t" /></template>
    <template v-else>
      <section v-for="b in buckets" :key="b.name"><h4 class="bucket">{{ b.name }}</h4><TaskRow v-for="t in b.items" :key="t.id" :task="t" /></section>
    </template>
    <p v-if="!data.tasks.length" class="muted empty">Задач пока нет. Нажми +, чтобы добавить.</p>
    <button v-if="finished.length" class="fin" @click="prefs.showDone = !prefs.showDone">
      <component :is="prefs.showDone ? ChevronDown : ChevronRight" :size="18" />Завершено {{ finished.length }}
    </button>
    <template v-if="prefs.showDone"><TaskRow v-for="t in finished" :key="t.id" :task="t" /></template>
    <button class="fab" aria-label="Добавить задачу" @click="ui.open('taskForm')"><Plus :size="28" /></button>
  </div>
</template>

<style scoped>
.title { font-size: 1.9rem; color: var(--primary); }
.sortbar { display: flex; align-items: center; gap: .4rem; color: var(--primary); margin-bottom: 1rem; padding: .3rem 0; }
.bucket { margin: 1rem 0 .4rem .3rem; font-size: .78rem; color: var(--muted); text-transform: uppercase; }
.fin { display: flex; align-items: center; gap: .3rem; color: var(--primary); padding: 1rem .2rem; font-weight: 600; }
.empty { text-align: center; padding: 2rem 0; }
.fab { position: fixed; bottom: calc(var(--nav-h) + 1rem); right: max(1rem, calc(50% - 15rem)); width: 3.7rem; height: 3.7rem; border-radius: 50%; background: var(--primary); color: var(--on-primary); display: grid; place-items: center; box-shadow: 0 6px 18px var(--shadow); z-index: 15; }
.fab:active { transform: scale(.94); }
</style>
