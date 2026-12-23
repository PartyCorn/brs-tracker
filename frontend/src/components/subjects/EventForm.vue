<script setup lang="ts">
// Консультация, зачёт или экзамен дисциплины: дата, время и сколько нужно баллов
import { computed, reactive, ref } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import DateField from '@/components/ui/DateField.vue'
import DoneButton from '@/components/ui/DoneButton.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import Segmented from '@/components/ui/Segmented.vue'
import TimeField from '@/components/ui/TimeField.vue'
import { today } from '@/lib/dates'
import { EV_NAMES, EV_ORDER, EV_SHORT, needPoints } from '@/lib/subjectEvents'
import { ListPlus } from 'lucide-vue-next'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { EvKind } from '@/types'

const p = defineProps<{ subjectId?: number; id?: number; kind?: EvKind }>()
const data = useData()
const ui = useUi()
const old = data.events.find((e) => e.id === p.id)
const subjectId = old?.subject_id ?? p.subjectId!
const subject = computed(() => data.subjects.find((s) => s.id === subjectId))
const form = reactive({ kind: (old?.kind ?? p.kind ?? 'exam') as EvKind, day: (old?.day ?? null) as string | null, time: old?.time ?? '' })
const busy = ref(false)
const kinds = EV_ORDER.map((k) => ({ value: k, label: EV_SHORT[k] }))
const need = computed(() => {
  const e = data.statsList.find((x) => x.subject.id === subjectId)
  return e ? needPoints(form.kind, e.subject, e.stats) : null
})

async function save() {
  if (busy.value) return
  if (!form.day) return ui.toast('Укажи дату')
  busy.value = true
  try {
    await data.saveEvent({ subject_id: subjectId, kind: form.kind, day: form.day, time: form.time, room: old?.room ?? '' }, p.id)
    ui.close()
  } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}
async function remove() {
  if (!confirm('Удалить событие?')) return
  await data.removeEvent(p.id!)
  ui.close()
}
</script>

<template>
  <BottomSheet :title="id ? EV_NAMES[form.kind] : 'Новое событие'" @close="ui.close()">
    <template #left><button class="tx" @click="ui.close()">Отмена</button></template>
    <template #right><DoneButton :busy="busy" @click="save" /></template>
    <p class="subj">{{ subject?.name }}</p>
    <FormGroup title="Что"><Segmented :model-value="form.kind" :options="kinds" @update:model-value="form.kind = $event as EvKind" /></FormGroup>
    <FormGroup title="Когда" :hint="old?.auto ? 'Дата из расписания Пульса. Если поправишь её, расписание её больше не изменит.' : id ? 'Дата задана вручную, расписание её не меняет.' : 'Можно добавить несколько событий, например две консультации.'">
      <DateField v-model="form.day" label="Дата" />
      <TimeField v-model="form.time" label="Время" :hint="form.time ? '' : 'необязательно'" />
      <button v-if="form.time" type="button" class="link" @click="form.time = ''">Убрать время</button>
    </FormGroup>
    <p v-if="need" class="need" :class="{ bad: need.n > 40 }">{{ need.text }}</p>
    <p v-if="form.day && form.day < today()" class="note">Эта дата уже прошла.</p>
    <p class="note">Напоминания приходят заранее, как настроено в уведомлениях: за неделю, за три дня, накануне и в день события.</p>
    <button v-if="id" class="btn block task" @click="ui.open('taskForm', { eventId: id })"><ListPlus :size="17" />Задача к событию</button>
    <button v-if="id" class="btn danger block del" @click="remove">Удалить событие</button>
  </BottomSheet>
</template>

<style scoped>
.subj { margin: .2rem 0 .6rem; font-weight: 600; }
.need { margin: .6rem 0 0; font-weight: 600; color: var(--primary); } .need.bad { color: var(--danger); }
.note { margin: .5rem 0 0; font-size: .8rem; color: var(--muted); }
.link { padding: .5rem 1rem; color: var(--primary); font-weight: 600; font-size: .85rem; }
.task { margin-top: 1rem; display: flex; align-items: center; justify-content: center; gap: .4rem; }
.del { margin-top: .6rem; }
</style>
