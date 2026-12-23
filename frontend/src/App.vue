<script setup lang="ts">
import { CalendarRange, LayoutGrid, ListChecks } from 'lucide-vue-next'
import { onMounted, watch } from 'vue'
import AwardBanner from '@/components/AwardBanner.vue'
import { loadNews, news } from '@/lib/news'
import { inbox, loadInbox } from '@/lib/inbox'
import { openTarget, parseTarget } from '@/lib/nav'
import SeasonalFx from '@/components/SeasonalFx.vue'
import InboxSheet from '@/components/InboxSheet.vue'
import SemestersSheet from '@/components/SemestersSheet.vue'
import EventForm from '@/components/subjects/EventForm.vue'
import AwardsSheet from '@/components/AwardsSheet.vue'
import { startParty } from '@/lib/party'
import { setApiHandlers } from '@/api'
import PasswordSheet from '@/components/PasswordSheet.vue'
import UsersSheet from '@/components/UsersSheet.vue'
import WhatsNewSheet from '@/components/WhatsNewSheet.vue'
import WrappedSheet from '@/components/WrappedSheet.vue'
import { sync } from '@/lib/offline'
import '@/stores/appPrefs'
import { LATEST } from '@/changelog'
import EventsSettings from '@/components/events/EventsSettings.vue'
import NotifySheet from '@/components/NotifySheet.vue'
import PulseSheet from '@/components/PulseSheet.vue'
import SettingsSheet from '@/components/SettingsSheet.vue'
import KmForm from '@/components/subjects/KmForm.vue'
import SubjectForm from '@/components/subjects/SubjectForm.vue'
import SubjectSheet from '@/components/subjects/SubjectSheet.vue'
import TaskForm from '@/components/tasks/TaskForm.vue'
import PickerSheet from '@/components/ui/PickerSheet.vue'
import { useAuth } from '@/stores/auth'
import { useData } from '@/stores/data'
import { useUi, type SheetName, type Tab } from '@/stores/ui'
import AuthView from '@/views/AuthView.vue'
import EventsView from '@/views/EventsView.vue'
import SubjectsView from '@/views/SubjectsView.vue'
import TasksView from '@/views/TasksView.vue'

const auth = useAuth()
const data = useData()
const ui = useUi()

const sheets: Record<SheetName, any> = {
  subject: SubjectSheet, subjectForm: SubjectForm, kmForm: KmForm, taskForm: TaskForm,
  picker: PickerSheet, settings: SettingsSheet, eventsSettings: EventsSettings, notify: NotifySheet, pulse: PulseSheet,
  whatsNew: WhatsNewSheet, password: PasswordSheet, users: UsersSheet, wrapped: WrappedSheet, awards: AwardsSheet, inbox: InboxSheet, semesters: SemestersSheet, eventForm: EventForm,
}
const tabs: { id: Tab; label: string; icon: any }[] = [
  { id: 'subjects', label: 'Дисциплины', icon: LayoutGrid },
  { id: 'tasks', label: 'Задания', icon: ListChecks },
  { id: 'events', label: 'События', icon: CalendarRange },
]

startParty()
watch(() => auth.user, (u) => { if (!u) { data.loaded = false; data.viewing = null; data.semesters = []; news.value = []; inbox.value = []; ui.awards = [] } else { loadNews(); loadInbox(); data.loadSemesters() } })
setApiHandlers(() => { auth.user = null }, (m) => ui.toast(m, undefined, true))
onMounted(async () => {
  await auth.check()
  if (auth.user) {
    await data.load().catch(() => {})
    if (auth.user.seen_version !== LATEST) ui.open('whatsNew') // один раз после обновления
    // ярлыки на значке приложения
    const go = new URLSearchParams(location.search).get('go')
    if (go === 'events') ui.tab = 'events'
    if (go === 'task') { ui.tab = 'tasks'; ui.open('taskForm') }
    // открыто по нажатию на push: сразу на нужный экран
    const { target, n } = parseTarget(new URLSearchParams(location.search))
    if (go || target) history.replaceState(history.state, '', '/')
    if (target) openTarget(target, { read: n, push: true })
  }
})
// сеть вернулась или приложение открыли снова: досылаем и обновляем
const resync = () => { if (auth.user) { data.load().catch(() => {}); loadNews(); loadInbox() } }
// приложение уже открыто: служба уведомлений сообщает о новом push и о нажатии на него
navigator.serviceWorker?.addEventListener('message', (e) => {
  if (!auth.user) return
  if (e.data?.type === 'push') resync()
  if (e.data?.type === 'nav') {
    const { target, n } = parseTarget(new URL(e.data.url, location.origin).searchParams)
    if (target) openTarget(target, { fresh: true, read: n, push: true })
  }
})
window.addEventListener('online', resync)
window.addEventListener('offline', () => { sync.offline = true })
document.addEventListener('visibilitychange', () => { if (!document.hidden) resync() })
setInterval(() => { if (sync.queue.length) resync() }, 30000)
window.addEventListener('keydown', (e) => { if (e.key === 'Escape') ui.close() })
</script>

<template>
  <template v-if="auth.checked">
    <AuthView v-if="!auth.user" />
    <template v-else>
      <SubjectsView v-if="ui.tab === 'subjects'" />
      <TasksView v-else-if="ui.tab === 'tasks'" />
      <EventsView v-else />
      <div v-if="sync.offline || sync.queue.length" class="net">{{ sync.offline ? 'Нет интернета' : 'Синхронизация' }}<template v-if="sync.queue.length">, ждут отправки: {{ sync.queue.length }}</template></div>
      <AwardBanner />
      <nav class="nav">
        <button v-for="t in tabs" :key="t.id" :class="{ on: ui.tab === t.id }" @click="ui.tab = t.id"><component :is="t.icon" :size="22" />{{ t.label }}</button>
      </nav>
      <component :is="sheets[s.name]" v-for="s in ui.stack" :key="s.id" v-bind="s.props" />
    </template>
  </template>
  <SeasonalFx />
  <div v-if="ui.toastMsg" class="toast" :class="{ err: ui.toastErr }"><span>{{ ui.toastMsg }}</span><button v-if="ui.toastAct" class="tact" @click="ui.runToast()">{{ ui.toastAct.label }}</button></div>
</template>
