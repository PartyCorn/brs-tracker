<script setup lang="ts">
import { BadgeCheck, ExternalLink } from 'lucide-vue-next'
import { computed, reactive, ref } from 'vue'
import { calcSubject } from '@/lib/calc'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import DoneButton from '@/components/ui/DoneButton.vue'
import DateField from '@/components/ui/DateField.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import NumberField from '@/components/ui/NumberField.vue'
import PrepFields from '@/components/ui/PrepFields.vue'
import Segmented from '@/components/ui/Segmented.vue'
import TitleInput from '@/components/ui/TitleInput.vue'
import ToggleRow from '@/components/ui/ToggleRow.vue'
import { kmBody, useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import { shortName } from '@/lib/names'
import type { Km, KmIn, KmStatus } from '@/types'

const p = defineProps<{ subjectId: number; id?: number; preset?: KmStatus }>()
const data = useData()
const ui = useUi()
const old = data.kms.find((k) => k.id === p.id)
const form = reactive<KmIn>(
  old ? kmBody(old)
    : { subject_id: p.subjectId, title: '', max_points: 10, min_points: 0, got: null, window_start: null, window_end: null, deadline: null, status: 'open', counts: true,
        prep: 'auto', lead: null, retake: false,
        pos: Math.max(-1, ...data.kms.filter((k) => k.subject_id === p.subjectId).map((k) => k.pos)) + 1 },
)
if (old && p.preset) form.status = p.preset
const createTask = reactive({ on: false })
const statuses = [{ value: 'open', label: 'Не сдано' }, { value: 'wait', label: 'Проверка' }, { value: 'done', label: 'Сдано' }, { value: 'missed', label: 'Пропуск' }]

const busy = ref(false)
/** Когда Пульс поставил оценку: 12 декабря, 15:30 */
const checked = computed(() => (old?.checked_at
  ? new Date(old.checked_at).toLocaleString('ru', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
  : ''))
const failing = computed(() => form.status === 'missed' || (form.status !== 'wait' && form.got !== null && form.got < form.min_points))
// что станет с допуском после этой отметки
const warn = computed(() => {
  const s = data.subjects.find((x) => x.id === form.subject_id)
  if (!s || !failing.value) return null
  const rest = data.kms.filter((k) => k.id !== p.id)
  const before = calcSubject(s, rest.concat(old ? [{ ...old, status: 'open', got: null, retake: false }] : []))
  const after = calcSubject(s, [...rest, { ...form, id: p.id ?? -1, prep_eff: 'normal' } as Km])
  if (after.access === 'lost' && before.access !== 'lost') return { lost: true, text: `После этого допуск будет потерян: сдано ${after.passed} из ${after.need} нужных работ, и сдать нужное количество уже не получится.` }
  if (after.access === 'tight' && before.access === 'free') return { lost: false, text: 'После этого запас по допуску закончится: дальше пропускать нельзя.' }
  return null
})

async function save() {
  if (busy.value) return
  if (!form.title.trim()) return ui.toast('Введи название КМ')
  const body: KmIn = { ...form, title: form.title.trim(), max_points: form.max_points || 0, min_points: form.min_points || 0 }
  // одна дата срока сдачи значит один день, перепутанные даты меняем местами
  if (!body.window_start) body.window_start = body.window_end
  if (!body.window_end) body.window_end = body.window_start
  if (body.window_start && body.window_end && body.window_end < body.window_start) [body.window_start, body.window_end] = [body.window_end, body.window_start]
  if (body.got !== null && body.status === 'open') body.status = 'done'
  if (warn.value?.lost && !confirm(warn.value.text + ' Всё равно сохранить?')) return
  busy.value = true
  try {
    await data.saveKm(body, p.id, { createTask: createTask.on })
    ui.close()
  } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}
async function remove() {
  if (!confirm('Удалить КМ?')) return
  await data.removeKm(p.id!)
  ui.close()
}
</script>

<template>
  <BottomSheet :title="id ? 'Контрольное мероприятие' : 'Новое КМ'" @close="ui.close()">
    <template #left><button class="tx" @click="ui.close()">Отмена</button></template>
    <template #right><DoneButton :busy="busy" @click="save" /></template>
    <TitleInput v-model="form.title" placeholder="Название КМ" />
    <FormGroup title="Баллы">
      <NumberField v-model="form.max_points" label="Максимум" />
      <NumberField v-model="form.min_points" label="Проходной балл" hint="ниже него баллы не засчитываются" />
      <NumberField v-model="form.got" :label="form.status === 'wait' ? 'Ожидаю' : 'Получено'" :hint="form.status === 'wait' ? 'сколько должны поставить' : 'пусто, пока нет оценки'" />
    </FormGroup>
    <section v-if="old && (old.grader || old.feedback || old.pulse_url)" class="card check">
      <div v-if="old.grader" class="who">
        <BadgeCheck :size="22" class="seal" />
        <div>
          <b>{{ shortName(old.grader) }}</b>
          <small>оценил(а)<template v-if="checked"> · {{ checked }}</template></small>
        </div>
      </div>
      <p v-if="old.feedback" class="fb">{{ old.feedback }}</p>
      <a v-if="old.pulse_url" class="sdo" :href="old.pulse_url" target="_blank" rel="noreferrer">Открыть работу в СДО<ExternalLink :size="16" /></a>
    </section>
    <FormGroup title="Статус" hint="Проверка: работа сдана, оценки ещё нет."><Segmented :model-value="form.status" :options="statuses" @update:model-value="form.status = $event as KmStatus" /></FormGroup>
    <p v-if="warn" class="warn" :class="{ lost: warn.lost }">{{ warn.text }}<template v-if="warn.lost"> Если работу можно переписать, включи «Можно переписать» ниже.</template></p>
    <FormGroup v-if="failing" title="Пересдача"><ToggleRow v-model="form.retake" label="Можно переписать" hint="заваленное не считается потерянным, пока есть шанс пересдать" /></FormGroup>
    <FormGroup title="Срок сдачи" hint="Когда работу можно сдать. Одна дата значит один день.">
      <DateField v-model="form.window_start" label="С" />
      <DateField v-model="form.window_end" label="По" />
    </FormGroup>
    <FormGroup title="Мой дедлайн" hint="Когда я сам хочу сдать работу.">
      <DateField v-model="form.deadline" label="Сдать до" />
    </FormGroup>
    <PrepFields v-model:prep="form.prep" v-model:lead="form.lead" />
    <FormGroup title="Допуск и задачи">
      <ToggleRow v-model="form.counts" label="Учитывать в допуске 75%" />
      <ToggleRow v-if="!id" v-model="createTask.on" label="Создать задачу" hint="один день в «Заданиях»: мой дедлайн или срок сдачи" />
    </FormGroup>
    <button v-if="id" class="btn danger block del" @click="remove">Удалить КМ</button>
  </BottomSheet>
</template>

<style scoped>
.del { margin-top: 1.4rem; }
.check { margin-top: 1.2rem; }
.who { display: flex; align-items: center; gap: .75rem; padding: .8rem 1rem; }
.who b { display: block; font-weight: 600; }
.who small { display: block; font-size: .78rem; }
.seal { flex: none; color: var(--ok); }
.fb { margin: 0; padding: .7rem 1rem; font-size: .9rem; white-space: pre-wrap; overflow-wrap: anywhere; user-select: text; -webkit-user-select: text; }
.sdo { display: flex; align-items: center; justify-content: space-between; gap: .5rem; padding: .8rem 1rem; color: var(--primary); font-weight: 600; text-decoration: none; }
.check > * + * { border-top: 1px solid var(--line); }
.warn { margin: 1rem 0 0; padding: .75rem .9rem; border-radius: 1rem; font-size: .9rem; background: color-mix(in srgb, var(--warn) 16%, var(--surface)); }
.warn.lost { background: color-mix(in srgb, var(--danger) 16%, var(--surface)); }
</style>
