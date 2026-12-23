<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import DoneButton from '@/components/ui/DoneButton.vue'
import DateField from '@/components/ui/DateField.vue'
import DateTimeField from '@/components/ui/DateTimeField.vue'
import PrepFields from '@/components/ui/PrepFields.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import SelectField from '@/components/ui/SelectField.vue'
import TitleInput from '@/components/ui/TitleInput.vue'
import ToggleRow from '@/components/ui/ToggleRow.vue'
import { fmtDateTime } from '@/lib/dates'
import { taskBody, useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import { fmtShort } from '@/lib/dates'
import { EV_TO, evLeft } from '@/lib/subjectEvents'
import type { Opt, SubjectEvent, TaskIn } from '@/types'

const p = defineProps<{ id?: number; subjectId?: number; eventId?: number }>()
const data = useData()
const ui = useUi()
const old = data.tasks.find((t) => t.id === p.id)
const form = reactive<TaskIn>(
  old ? taskBody(old)
    : { subject_id: p.subjectId ?? null, km_id: null, title: '', start: null, deadline: null, done: false, star: false, note: '', prep: 'auto', lead: null, remind_at: null, event_id: null },
)

// консультации, зачёты и экзамены дисциплины: срок задачи можно привязать к дате события, тогда он поедет за ней
const upcoming = computed(() => (form.subject_id === null ? [] : data.eventsOf(form.subject_id).filter((e) => evLeft(e) >= 0)))
function pickEvent(e: SubjectEvent) {
  if (form.event_id === e.id) { form.event_id = null; return }
  form.event_id = e.id
  form.deadline = e.day
}
watch(() => form.deadline, (d) => { // своя дата отвязывает задачу от события
  const e = data.events.find((x) => x.id === form.event_id)
  if (e && d !== e.day) form.event_id = null
})
if (!old && p.eventId) {
  const e = data.events.find((x) => x.id === p.eventId)
  if (e) { form.subject_id = e.subject_id; form.event_id = e.id; form.deadline = e.day }
}

const subjectOpts = computed<Opt[]>(() => [{ value: null, label: 'Без дисциплины' }, ...data.subjects.map((s) => ({ value: s.id, label: s.name }))])
// КМ показываем только выбранной дисциплины, а без неё все с группами
const kmOpts = computed<Opt[]>(() => [
  { value: null, label: 'Без КМ' },
  ...data.kms
    .filter((k) => form.subject_id === null || k.subject_id === form.subject_id)
    .map((k) => ({ value: k.id, label: k.title, group: form.subject_id === null ? data.subjects.find((s) => s.id === k.subject_id)?.name : undefined })),
])
const setSubject = (v: string | number | null) => {
  form.subject_id = v as number | null
  const km = data.kms.find((k) => k.id === form.km_id)
  if (km && km.subject_id !== form.subject_id) form.km_id = null
  const ev = data.events.find((x) => x.id === form.event_id)
  if (ev && ev.subject_id !== form.subject_id) form.event_id = null
}
const setKm = (v: string | number | null) => {
  form.km_id = v as number | null
  const km = data.kms.find((k) => k.id === v)
  if (km) form.subject_id = km.subject_id
}

const busy = ref(false)

async function save() {
  if (busy.value) return
  if (!form.title.trim()) return ui.toast('Введи название задачи')
  busy.value = true
  try {
    await data.saveTask({ ...form, title: form.title.trim() }, p.id)
    ui.close()
  } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}
async function remove() {
  if (!confirm('Удалить задачу?')) return
  await data.removeTask(p.id!)
  ui.close()
}
</script>

<template>
  <BottomSheet :title="id ? 'Задача' : 'Новая задача'" @close="ui.close()">
    <template #left><button class="tx" @click="ui.close()">Отмена</button></template>
    <template #right><DoneButton :busy="busy" @click="save" /></template>
    <TitleInput v-model="form.title" placeholder="Название задачи" />
    <FormGroup><ToggleRow v-model="form.star" label="Важное" /></FormGroup>
    <FormGroup title="Привязка">
      <SelectField :model-value="form.subject_id" label="Дисциплина" :options="subjectOpts" @update:model-value="setSubject" />
      <SelectField :model-value="form.km_id" label="КМ" :options="kmOpts" @update:model-value="setKm" />
    </FormGroup>
    <FormGroup title="Сроки">
      <DateField v-model="form.start" label="Начать с" hint="необязательно" />
      <DateField v-model="form.deadline" label="Срок" />
      <div v-if="upcoming.length" class="evpick">
        <button v-for="e in upcoming" :key="e.id" type="button" :class="{ on: form.event_id === e.id }" @click="pickEvent(e)">К {{ EV_TO[e.kind] }} · {{ fmtShort(e.day) }}</button>
      </div>
    </FormGroup>
    <PrepFields v-model:prep="form.prep" v-model:lead="form.lead" />
    <FormGroup title="Напоминание" hint="Придёт уведомлением в это время. Уведомления включаются в настройках."><DateTimeField v-model="form.remind_at" label="Напомнить" /></FormGroup>
    <FormGroup title="Заметка"><textarea maxlength="5000" v-model="form.note" class="area" rows="3" placeholder="Заметка к задаче" /></FormGroup>
    <p v-if="old" class="info muted">Создана {{ fmtDateTime(old.created_at) }} · изменена {{ fmtDateTime(old.updated_at) }}</p>
    <button v-if="id" class="btn danger block del" @click="remove">Удалить задачу</button>
  </BottomSheet>
</template>

<style scoped>.evpick { display: flex; gap: .4rem; flex-wrap: wrap; padding: .6rem .9rem; }
.evpick button { padding: .35rem .8rem; border-radius: 99px; background: var(--surface-2); border: 1px solid var(--line); font-size: .8rem; font-weight: 600; color: var(--muted); }
.evpick button.on { background: color-mix(in srgb, var(--primary) 16%, transparent); color: var(--primary); border-color: transparent; }
.del { margin-top: 1rem; } .info { margin-top: 1rem; font-size: .8rem; text-align: center; }</style>
