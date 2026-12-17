<script setup lang="ts">
import { Archive, Bell, Check, ChevronRight, Download, KeyRound, LogOut, RefreshCw, Sparkles, Users } from 'lucide-vue-next'
import { computed } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import ColorPick from '@/components/ui/ColorPick.vue'
import Segmented from '@/components/ui/Segmented.vue'
import ToggleRow from '@/components/ui/ToggleRow.vue'
import { appPrefs } from '@/stores/appPrefs'
import { canVibrate } from '@/lib/haptics'
import { install, installProblem, isIos, pwa } from '@/lib/pwa'
import { useAuth } from '@/stores/auth'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'

const auth = useAuth()
const data = useData()
const ui = useUi()
// что сказать про установку: ошибка, подсказка для iPhone или для Android
const installHint = computed(() => {
  if (pwa.installed) return ''
  const bad = installProblem()
  if (bad) return bad
  if (pwa.event) return ''
  return isIos ? 'В Safari нажми «Поделиться», затем «На экран Домой».' : 'Открой меню браузера и выбери «Установить приложение» или «Добавить на главный экран».'
})
async function logout() { ui.close(); await auth.logout() }
async function reset() {
  if (!confirm('Начать новый семестр? Текущие дисциплины, КМ и задачи сохранятся в «Прошлых семестрах», вернуть их можно в любой момент. Главный экран станет пустым.')) return
  await data.resetSemester()
  ui.close()
}
</script>

<template>
  <BottomSheet title="Настройки" @close="ui.close()">
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <FormGroup title="Приложение" :hint="installHint">
      <button class="row tap" style="width: 100%" @click="ui.open('notify')"><Bell :size="18" class="muted" /><span class="lb">Уведомления</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <button class="row tap" style="width: 100%" @click="ui.open('pulse')"><RefreshCw :size="18" class="muted" /><span class="lb">Пульс МИРЭА</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <div v-if="pwa.installed" class="row"><Check :size="18" class="ok" /><span class="lb">Приложение установлено</span></div>
      <button v-else-if="pwa.event" class="row tap" style="width: 100%" @click="install"><Download :size="18" class="muted" /><span class="lb">Установить приложение</span></button>
    </FormGroup>
    <FormGroup title="Тема"><Segmented v-model="appPrefs.theme" :options="[{ value: 'dark', label: 'Тёмная' }, { value: 'light', label: 'Светлая' }, { value: 'system', label: 'Системная' }]" /></FormGroup>
    <FormGroup title="Акцентный цвет"><ColorPick v-model="appPrefs.accent" /></FormGroup>
    <FormGroup v-if="canVibrate" title="Отклик"><ToggleRow v-model="appPrefs.vibro" label="Вибрация" /></FormGroup>
    <FormGroup title="Экспериментальные функции">
      <ToggleRow v-model="appPrefs.now" label="Что делать сейчас" hint="самая срочная работа над дисциплинами" />
    </FormGroup>
    <button class="btn block" style="margin-top: 1rem" @click="ui.open('wrapped')">Итоги семестра</button>
    <button class="btn block" style="margin-top: .6rem" @click="ui.open('awards')">Достижения</button>
    <FormGroup :title="`Аккаунт: ${auth.user?.login}`">
      <button class="row tap" style="width: 100%" @click="ui.open('whatsNew')"><Sparkles :size="18" class="muted" /><span class="lb">Что нового</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <button class="row tap" style="width: 100%" @click="ui.open('password')"><KeyRound :size="18" class="muted" /><span class="lb">Сменить пароль</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <button v-if="auth.user?.admin" class="row tap" style="width: 100%" @click="ui.open('users')"><Users :size="18" class="muted" /><span class="lb">Админка</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <button class="row tap" style="width: 100%" @click="logout"><LogOut :size="18" class="muted" /><span class="lb">Выйти</span></button>
    </FormGroup>
    <details class="danger-zone">
      <summary><Archive :size="16" /> Семестры</summary>
      <button v-if="data.semesters.length" class="card row tap" style="width: 100%" @click="ui.open('semesters')"><Archive :size="18" class="muted" /><span class="lb">Прошлые семестры: {{ data.semesters.length }}</span><ChevronRight :size="18" class="muted" style="margin-left: auto" /></button>
      <p class="muted">Закончился семестр? Текущие дисциплины, КМ и задачи переедут в «Прошлые семестры», откуда их можно вернуть в любой момент. Главный экран начнётся с чистого листа.</p>
      <p v-if="data.viewing !== null" class="muted">Сейчас открыт прошлый семестр. Вернись к текущему, чтобы начать новый.</p>
      <button v-else class="btn block" @click="reset">Новый семестр</button>
    </details>
  </BottomSheet>
</template>

<style scoped>
.danger-zone { margin-top: 1.6rem; padding: .3rem .2rem; }
summary { display: flex; align-items: center; gap: .4rem; color: var(--muted); padding: .6rem .3rem; cursor: pointer; }
p { margin: .4rem .3rem .8rem; font-size: .85rem; }
</style>
