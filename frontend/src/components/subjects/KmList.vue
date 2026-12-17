<script setup lang="ts">
import { CircleCheck, CircleX, Circle, Flag, GripVertical, CalendarRange, Plus, Hourglass } from 'lucide-vue-next'
import { ref } from 'vue'
import { fmtRange, fmtShort } from '@/lib/dates'
import { kmRetake } from '@/lib/calc'
import { shortName } from '@/lib/names'
import type { Km } from '@/types'

defineProps<{ kms: Km[] }>()
const emit = defineEmits<{ open: [id: number]; add: []; reorder: [ids: number[]] }>()
const list = ref<HTMLElement | null>(null)
/** Дата проверки из Пульса: 12 декабря */
// месяц сокращённо: окт, дек, сент, мая
const fmtDay = (s: string) => new Date(s).toLocaleDateString('ru', { day: 'numeric', month: 'short' }).replace('.', '')

// перетаскивание за ручку: строка едет за пальцем, порядок считается при отпускании
function drag(e: PointerEvent, id: number) {
  const grip = e.currentTarget as HTMLElement
  const row = grip.closest<HTMLElement>('.km')!
  const rows = [...list.value!.querySelectorAll<HTMLElement>('.km')]
  const y0 = e.clientY
  grip.setPointerCapture(e.pointerId)
  row.classList.add('moving')
  const move = (ev: PointerEvent) => { row.style.transform = `translateY(${ev.clientY - y0}px)` }
  const up = () => {
    grip.removeEventListener('pointermove', move)
    grip.removeEventListener('pointerup', up)
    grip.removeEventListener('pointercancel', up)
    const mid = (r: HTMLElement) => r.getBoundingClientRect().top + r.offsetHeight / 2
    const cy = mid(row)
    const others = rows.filter((r) => r !== row)
    const ids = others.map((r) => Number(r.dataset.id))
    ids.splice(others.filter((r) => mid(r) < cy).length, 0, id)
    row.classList.remove('moving')
    row.style.transform = ''
    emit('reorder', ids)
  }
  grip.addEventListener('pointermove', move)
  grip.addEventListener('pointerup', up)
  grip.addEventListener('pointercancel', up)
}
</script>

<template>
  <div ref="list" class="card">
    <div v-for="k in kms" :key="k.id" class="km row tap" :data-id="k.id" @click="emit('open', k.id)">
      <span class="grip nodrag" @pointerdown.prevent="drag($event, k.id)" @click.stop><GripVertical :size="18" /></span>
      <CircleCheck v-if="k.status === 'done'" :size="20" class="ok" />
      <CircleX v-else-if="k.status === 'missed'" :size="20" class="bad" />
      <Hourglass v-else-if="k.status === 'wait'" :size="20" style="color: var(--primary)" />
      <Circle v-else :size="20" class="muted" />
      <div class="txt">
        <span class="lb">{{ k.title }}</span>
        <div class="chips">
          <span v-if="k.window_start || k.window_end" class="chip"><CalendarRange :size="12" />{{ fmtRange(k.window_start, k.window_end) }}</span>
          <span v-if="k.deadline" class="chip warn"><Flag :size="12" />{{ fmtShort(k.deadline) }}</span>
          <span v-if="k.status === 'wait'" class="chip">ждёт оценки</span>
          <span v-if="kmRetake(k)" class="chip warn">можно переписать</span>
          <span v-if="!k.counts" class="chip">вне допуска</span>
          <span v-if="k.grader" class="chip who"><span class="nm">{{ shortName(k.grader) }}</span><span v-if="k.checked_at" class="dt">· {{ fmtDay(k.checked_at) }}</span></span>
        </div>
      </div>
      <div class="pts">
        <b :class="{ bad: k.status !== 'wait' && k.got !== null && k.got < k.min_points }">{{ k.status === 'wait' && k.got !== null ? '≈' : '' }}{{ k.got ?? '–' }}/{{ k.max_points }}</b>
        <small>мин. {{ k.min_points }}</small>
      </div>
    </div>
    <button class="row tap add" @click="emit('add')"><Plus :size="18" /> Добавить КМ</button>
  </div>
</template>

<style scoped>
.grip { touch-action: none; color: var(--muted); padding: .4rem .1rem; cursor: grab; display: grid; }
.km.moving { background: var(--surface-3); box-shadow: 0 6px 18px var(--shadow); z-index: 2; }
.chips { display: flex; flex-wrap: wrap; gap: .3rem; margin-top: .25rem; }
.pts { flex: none; text-align: right; white-space: nowrap; } .pts b { display: block; }
/* длинное имя сокращается многоточием, дата остаётся целой и не заходит под баллы */
.chip.who { max-width: 100%; min-width: 0; }
.chip.who .nm { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
.chip.who .dt { flex: none; }
.add { width: 100%; justify-content: center; color: var(--primary); font-weight: 600; }
</style>
