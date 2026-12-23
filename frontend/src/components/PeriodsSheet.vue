<script setup lang="ts">
// Даты зачётной недели и сессии. По умолчанию их берёт расписание Пульса, здесь можно задать свои.
import { reactive, ref } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import DateField from '@/components/ui/DateField.vue'
import DoneButton from '@/components/ui/DoneButton.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { PeriodsIn } from '@/types'

const data = useData()
const ui = useUi()
const start: PeriodsIn = {
  credits_start: data.periods.credits_start, credits_end: data.periods.credits_end,
  exams_start: data.periods.exams_start, exams_end: data.periods.exams_end,
}
const form = reactive<PeriodsIn>({ ...start })
const busy = ref(false)

const hintFor = (kind: 'credits' | 'exams') => {
  const auto = data.periods[`${kind}_auto`]
  const has = !!start[`${kind}_start`]
  if (!has) return 'Пока пусто. Даты подтянутся из расписания Пульса или задай их сами.'
  return auto ? 'Даты взяты из расписания Пульса. Поменяешь их, и расписание больше их не тронет.' : 'Даты заданы вручную. Очисти их, чтобы снова брать из расписания.'
}

async function save() {
  if (busy.value) return
  for (const k of ['credits', 'exams'] as const) {
    const a = form[`${k}_start`]
    const b = form[`${k}_end`]
    if ((a || b) && (!a || !b)) return ui.toast('Укажи обе даты: начало и конец')
    if (a && b && a > b) return ui.toast('Начало не может быть позже конца')
  }
  // даты из расписания, которые не трогали, не превращаем в ручные
  const body = { ...form }
  for (const k of ['credits', 'exams'] as const) {
    if (data.periods[`${k}_auto`] && form[`${k}_start`] === start[`${k}_start`] && form[`${k}_end`] === start[`${k}_end`]) {
      body[`${k}_start`] = body[`${k}_end`] = null
    }
  }
  busy.value = true
  try { await data.savePeriods(body); ui.close() } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}
</script>

<template>
  <BottomSheet title="Зачёты и сессия" @close="ui.close()">
    <template #left><button class="tx" @click="ui.close()">Отмена</button></template>
    <template #right><DoneButton :busy="busy" @click="save" /></template>
    <FormGroup title="Зачётная неделя" :hint="hintFor('credits')">
      <DateField v-model="form.credits_start" label="Начало" />
      <DateField v-model="form.credits_end" label="Конец" />
    </FormGroup>
    <FormGroup title="Сессия" :hint="hintFor('exams')">
      <DateField v-model="form.exams_start" label="Начало" />
      <DateField v-model="form.exams_end" label="Конец" />
    </FormGroup>
  </BottomSheet>
</template>
