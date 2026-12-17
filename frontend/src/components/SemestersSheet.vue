<script setup lang="ts">
import { Check, Pencil, RotateCcw, Trash2 } from 'lucide-vue-next'
import { onMounted } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { Semester } from '@/types'

const data = useData()
const ui = useUi()
onMounted(() => data.loadSemesters())

const date = (s: string) => new Date(s + 'Z').toLocaleDateString('ru', { day: 'numeric', month: 'short', year: 'numeric' })
async function pick(id: number | null) {
  try { await data.view(id) } catch { ui.toast('Не получилось открыть, нужен интернет', undefined, true); return }
  await ui.closeAll()
}
async function rename(s: Semester) {
  const name = prompt('Название семестра', s.name)?.trim()
  if (name && name !== s.name) await data.renameSemester(s.id, name).catch(() => {})
}
async function restore(s: Semester) {
  if (!confirm(`Сделать «${s.name}» текущим? Всё, что сейчас в текущем семестре, уйдёт в архив.`)) return
  try { await data.restoreSemester(s.id) } catch { return }
  ui.toast('Семестр стал текущим')
  await ui.closeAll()
}
async function remove(s: Semester) {
  if (!confirm(`Удалить «${s.name}» вместе с дисциплинами, КМ и задачами? Это нельзя отменить.`)) return
  await data.removeSemester(s.id).catch(() => {})
}
</script>

<template>
  <BottomSheet title="Прошлые семестры" @close="ui.close()">
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <FormGroup title="Показывать" hint="Прошлый семестр можно смотреть и править так же, как текущий. Кнопка со стрелкой делает его текущим, а нынешний текущий уходит в архив.">
      <button class="row tap" style="width: 100%" @click="pick(null)">
        <div class="txt"><span class="lb">Текущий семестр</span></div>
        <Check v-if="data.viewing === null" :size="18" class="ok" />
      </button>
      <div v-for="s in data.semesters" :key="s.id" class="row tap" @click="pick(s.id)">
        <div class="txt"><span class="lb">{{ s.name }}</span><small>дисциплин: {{ s.subjects }} · КМ: {{ s.kms }} · в архиве с {{ date(s.archived_at) }}</small></div>
        <Check v-if="data.viewing === s.id" :size="18" class="ok" />
        <button class="ib" aria-label="Сделать текущим" title="Сделать текущим" @click.stop="restore(s)"><RotateCcw :size="16" /></button>
        <button class="ib" aria-label="Переименовать" @click.stop="rename(s)"><Pencil :size="16" /></button>
        <button class="ib" aria-label="Удалить семестр" @click.stop="remove(s)"><Trash2 :size="16" /></button>
      </div>
    </FormGroup>
    <p v-if="!data.semesters.length" class="muted empty">Прошлых семестров пока нет.</p>
  </BottomSheet>
</template>

<style scoped>
.ib { flex: none; color: var(--muted); padding: .45rem; border-radius: .6rem; }
.empty { text-align: center; padding: 1.5rem 0; }
button.row { text-align: left; }
</style>
