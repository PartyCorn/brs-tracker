<script setup lang="ts">
import { fact } from '@/lib/facts'
import { ChevronRight, KeyRound, LogIn, RefreshCw, Unlink } from 'lucide-vue-next'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api } from '@/api'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import FormGroup from '@/components/ui/FormGroup.vue'
import NumberField from '@/components/ui/NumberField.vue'
import ToggleRow from '@/components/ui/ToggleRow.vue'
import { r2 } from '@/lib/calc'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import type { PulseDiscipline, PulseState } from '@/types'

const ui = useUi()
const data = useData()
const st = reactive<PulseState>({ status: 'off', need_code: false, login: '', message: '', auto: true, scores: true, push_changes: true, every_min: 60, last_sync: null, subjects: 0, kms: 0, disciplines: [], hidden_kms: 0 })
const login = ref('')
const password = ref('')
const code = ref('')
const busy = ref(false)
const loaded = ref(false)
/** Код подтверждения: МИРЭА присылает его на почту после пароля. */
const needCode = computed(() => st.need_code || st.status === 'code')
const canSubmit = computed(() => (needCode.value ? code.value.trim().length >= 4 : login.value.trim().length >= 3 && password.value.length > 0))

onMounted(async () => {
  try {
    Object.assign(st, await api<PulseState>('GET', '/api/pulse'))
    login.value = st.login
  } catch { /* ошибку покажет уведомление */ }
  loaded.value = true
})

async function submit() {
  if (busy.value || !canSubmit.value) return
  busy.value = true
  try {
    const body = needCode.value
      ? { login: st.login || login.value.trim(), code: code.value.trim() }
      : { login: login.value.trim(), password: password.value }
    Object.assign(st, await api<PulseState>('POST', '/api/pulse/login', body))
    code.value = ''
    login.value = st.login || login.value
    if (st.status === 'ok') {
      password.value = ''
      fact('pulse')
      ui.toast('Вход в Пульс выполнен')
      await sync()
    }
  } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}

async function refresh() {
  Object.assign(st, await api<PulseState>('GET', '/api/pulse'))
}

async function runSync() {
  const r = await api<{ changes: number; kms: number; merged: number; pending: number }>('POST', '/api/pulse/sync')
  await refresh()
  await data.load()
  const done = [r.kms && `новых КМ: ${r.kms}`, r.changes && `оценок: ${r.changes}`, r.merged && `слито дублей: ${r.merged}`].filter(Boolean).join(', ')
  ui.toast(r.pending ? 'Выбери, что делать с дисциплинами' : done ? `Готово, ${done}` : 'Всё уже актуально')
}

async function sync() {
  busy.value = true
  try { await runSync() } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}

// --- сопоставление дисциплин ---
const pending = computed(() => st.disciplines.filter((d) => !d.link))
const linked = computed(() => st.disciplines.filter((d) => d.link))
const picks = reactive<Record<string, string>>({})
const names = reactive<Record<string, string>>({})
const choiceOf = (d: PulseDiscipline) => d.link || picks[d.id] || d.suggest
const nameOf = (d: PulseDiscipline) => names[d.id] ?? d.short
const own = (id: string) => data.subjects.find((s) => String(s.id) === id)
const label = (value: string) => (value === 'new' ? 'Создать новую' : value === 'skip' ? 'Не синхронизировать' : own(value)?.name ?? '')

function choose(d: PulseDiscipline) {
  // занятые другими дисциплинами Пульса не предлагаем
  const taken = new Set(st.disciplines.filter((x) => x.id !== d.id).map(choiceOf))
  ui.open('picker', {
    title: d.short,
    value: choiceOf(d),
    options: [
      { value: 'new', label: 'Создать новую' },
      { value: 'skip', label: 'Не синхронизировать' },
      ...data.subjects.filter((s) => !taken.has(String(s.id))).map((s) => ({ value: String(s.id), label: s.name, group: 'Связать с моей' })),
    ],
    pick: (v: string | number | null) => {
      ui.close()
      if (!d.link) picks[d.id] = String(v)
      else if (String(v) !== d.link) resolve([{ id: d.id, link: String(v) }])
    },
  })
}

async function resolve(choices: { id: string; link: string; name?: string }[]) {
  if (busy.value) return
  busy.value = true
  try {
    Object.assign(st, await api<PulseState>('POST', '/api/pulse/resolve', { choices }))
    await runSync()
  } catch { /* ошибку покажет уведомление */ } finally { busy.value = false }
}
const connect = () => resolve(pending.value.map((d) => ({ id: d.id, link: choiceOf(d), name: nameOf(d) })))

async function restore() {
  try {
    Object.assign(st, await api<PulseState>('POST', '/api/pulse/restore-kms'))
    await sync()
  } catch { /* toast */ }
}

async function unlink() {
  if (st.status === 'ok' && !confirm('Выйти из Пульса? Связанные дисциплины и баллы останутся, но обновления перестанут приходить.')) return
  try { Object.assign(st, await api<PulseState>('POST', '/api/pulse/unlink')) } catch { /* toast */ }
}

// настройки сохраняются сами, чуть погодя после последнего изменения
let timer = 0
watch(() => [st.auto, st.scores, st.push_changes, st.every_min], () => {
  if (!loaded.value || st.status !== 'ok') return
  clearTimeout(timer)
  timer = window.setTimeout(() => {
    api<PulseState>('PUT', '/api/pulse/prefs', {
      auto: st.auto, scores: st.scores, push_changes: st.push_changes, every_min: Math.max(15, st.every_min || 60),
    }).then((s) => Object.assign(st, s)).catch(() => {})
  }, 500)
})

const lastSync = computed(() => {
  if (!st.last_sync) return 'пока не было'
  // сервер отдаёт UTC без метки: без Z браузер прочитает его как местное время
  const iso = /Z|[+-]\d{2}:\d{2}$/.test(st.last_sync) ? st.last_sync : st.last_sync + 'Z'
  return new Date(iso).toLocaleString('ru', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
})
</script>

<template>
  <BottomSheet title="Пульс МИРЭА" @close="ui.close()">
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <p class="note">Дисциплины, баллы и работы СДО из Пульса обновляются сами.</p>

    <form v-if="st.status !== 'ok'" class="login" @submit.prevent="submit">
      <template v-if="!needCode">
        <input v-model="login" class="field" placeholder="Логин МИРЭА" autocapitalize="none" autocomplete="username" maxlength="64">
        <input v-model="password" class="field" type="password" placeholder="Пароль" autocomplete="current-password" maxlength="128">
      </template>
      <input v-else v-model="code" class="field" placeholder="Код с почты" inputmode="numeric" autocomplete="one-time-code" maxlength="32">
      <button class="btn primary block" :disabled="busy || !canSubmit">
        <component :is="needCode ? KeyRound : LogIn" :size="18" />
        {{ needCode ? 'Подтвердить вход' : 'Войти в Пульс' }}
      </button>
    </form>
    <button v-if="needCode && st.status !== 'ok'" class="tx again" @click="unlink">Начать вход заново</button>
    <p v-if="st.message" class="note" :class="{ bad: st.status === 'error' }">{{ st.message }}</p>
    <p v-if="st.status !== 'ok'" class="note muted">Пароль остаётся у МИРЭА: приложение хранит только сессию, поэтому вход не слетает.</p>

    <template v-if="st.status === 'ok'">
      <div class="card box">
        <div class="row"><span class="lb">Вход</span><b>{{ st.login }}</b></div>
        <div class="row"><span class="lb">Связано</span><b>{{ st.subjects }} дисциплин · {{ st.kms }} КМ</b></div>
        <div class="row"><span class="lb">Синхронизация</span><b>{{ lastSync }}</b></div>
      </div>
      <button class="btn primary block go" :disabled="busy" @click="sync">
        <RefreshCw :size="18" :class="{ spin: busy }" />{{ busy ? 'Обновляем…' : 'Синхронизировать сейчас' }}
      </button>

      <FormGroup v-if="pending.length" title="Сопоставь дисциплины" hint="Если дисциплина у тебя уже есть, выбери её: баллы и КМ добавятся туда без дублей.">
        <div v-for="d in pending" :key="d.id" class="match">
          <span class="full">{{ d.name }}</span>
          <small>{{ d.kms ? `работ СДО: ${d.kms}` : 'без работ СДО' }}</small>
          <button class="pick" @click="choose(d)"><span>{{ label(choiceOf(d)) }}</span><ChevronRight :size="16" /></button>
          <input v-if="choiceOf(d) === 'new'" class="name" :value="nameOf(d)" aria-label="Название новой дисциплины" maxlength="200" @input="names[d.id] = ($event.target as HTMLInputElement).value">
        </div>
      </FormGroup>
      <button v-if="pending.length" class="btn primary block go" :disabled="busy" @click="connect">Подключить выбранное</button>

      <FormGroup v-if="linked.length" title="Дисциплины" hint="Нажми, чтобы связать с другой или отключить.">
        <button v-for="d in linked" :key="d.id" class="row tap disc" :disabled="busy" @click="choose(d)">
          <div class="txt">
            <span class="lb" :class="{ off: d.link === 'skip' }">{{ d.link === 'skip' ? d.name : own(d.link)?.name ?? d.name }}</span>
            <small v-if="d.link === 'skip'">не синхронизируется</small>
            <small v-else-if="own(d.link) && own(d.link)!.name !== d.name">в Пульсе: {{ d.name }}</small>
          </div>
          <ChevronRight :size="18" class="muted" />
        </button>
      </FormGroup>
      <button v-if="st.hidden_kms" class="tx again" :disabled="busy" @click="restore">Вернуть удалённые КМ: {{ st.hidden_kms }}</button>

      <FormGroup title="Автоматически" hint="Проверяем Пульс по расписанию приложения, пока открыто приложение или работает сервер.">
        <ToggleRow v-model="st.auto" label="Обновлять само" />
        <NumberField v-model="st.every_min" label="Каждые" suffix="мин." hint="минимум 15" />
      </FormGroup>

      <FormGroup title="Что обновлять">
        <ToggleRow v-model="st.scores" label="Баллы дисциплин" hint="выключи, если вёл баллы руками" />
        <ToggleRow v-model="st.push_changes" label="Push при новой оценке" hint="когда проверяющий поставил балл; в ленте уведомлений запись остаётся и без push" />
      </FormGroup>

      <button class="btn block out" @click="unlink"><Unlink :size="18" />Выйти из Пульса</button>
    </template>
  </BottomSheet>
</template>

<style scoped>
.note { margin: 1rem .3rem 0; font-size: .85rem; }
.note.bad { color: var(--danger); }
.note.muted { color: var(--muted); }
.login { display: flex; flex-direction: column; gap: .7rem; margin-top: 1rem; }
.field { background: var(--surface); border: 1px solid var(--line); border-radius: .9rem; padding: .85rem 1rem; color: var(--fg); font: inherit; font-size: 16px; outline: none; }
.field:focus { border-color: var(--primary); }
.box { margin-top: 1rem; padding: .3rem 1rem; }
.box b { margin-left: auto; font-weight: 600; text-align: right; }
.go { margin-top: 1rem; }
.go:disabled { opacity: .6; }
.out { margin-top: 1.2rem; color: var(--danger); }
.again { display: flex; margin: .6rem auto 0; }
.match { display: flex; flex-direction: column; gap: .4rem; padding: .8rem 1rem; }
.match + .match { border-top: 1px solid var(--line); }
.match .full { font-weight: 600; line-height: 1.25; }
.pick, .name { width: 100%; min-width: 0; padding: .55rem .75rem; border: 1px solid var(--line); border-radius: .7rem; background: var(--surface-2); color: var(--fg); }
.pick { display: flex; align-items: center; justify-content: space-between; gap: .5rem; text-align: left; }
.pick span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.name { font: inherit; font-size: 16px; outline: none; }
.name:focus { border-color: var(--primary); }
.disc { width: 100%; text-align: left; }
.lb.off { color: var(--muted); }
.spin { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .spin { animation: none; } }
</style>
