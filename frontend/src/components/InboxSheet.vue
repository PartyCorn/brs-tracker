<script setup lang="ts">
import { BellRing, CalendarClock, CheckCheck, CircleHelp, Flame, GraduationCap, Hourglass, RefreshCw, Settings, Trash2, X } from 'lucide-vue-next'
import { computed, onMounted } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import { clearInbox, inbox, loadInbox, markAll, removeItem, unread } from '@/lib/inbox'
import { openTarget } from '@/lib/nav'
import { useUi } from '@/stores/ui'
import type { InboxItem, Target } from '@/types'

const ui = useUi()
onMounted(loadInbox)

const ICONS: Record<string, any> = { grade: GraduationCap, digest: CalendarClock, evening: CalendarClock, overload: Flame, ask: CircleHelp, stale: Hourglass, remind: BellRing, pulse: RefreshCw }
const when = (s: string) => new Date(s + 'Z')
const dayKey = (d: Date) => d.toLocaleDateString('sv')
const label = (d: Date) => {
  const k = dayKey(d)
  const now = new Date()
  if (k === dayKey(now)) return 'Сегодня'
  if (k === dayKey(new Date(now.getTime() - 864e5))) return 'Вчера'
  return d.toLocaleDateString('ru', { day: 'numeric', month: 'long' })
}
const groups = computed(() => {
  const out: { name: string; items: InboxItem[] }[] = []
  for (const i of inbox.value) {
    const name = label(when(i.created_at))
    if (out[out.length - 1]?.name === name) out[out.length - 1].items.push(i)
    else out.push({ name, items: [i] })
  }
  return out
})
const time = (s: string) => when(s).toLocaleTimeString('ru', { hour: '2-digit', minute: '2-digit' })

// открывается поверх ленты: «Назад» возвращает к списку
const open = (i: InboxItem) => openTarget(i.target as Target, { read: i.id }).then(() => { if (!i.read) i.read = true })
function clear() { if (confirm('Очистить ленту уведомлений?')) clearInbox() }
</script>

<template>
  <BottomSheet title="Уведомления" @close="ui.close()">
    <template #left><button class="tx" aria-label="Настройки уведомлений" @click="ui.open('notify')"><Settings :size="16" />Настроить</button></template>
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <div v-if="inbox.length" class="tools">
      <button class="tx" :disabled="!unread" @click="markAll()"><CheckCheck :size="16" />Прочитать все</button>
      <button class="tx" @click="clear"><Trash2 :size="16" />Очистить</button>
    </div>
    <section v-for="g in groups" :key="g.name" class="day">
      <h4>{{ g.name }}</h4>
      <div class="card">
        <div v-for="i in g.items" :key="i.id" class="row tap item" :class="{ new: !i.read }" @click="open(i)">
          <span class="ic"><component :is="ICONS[i.kind] ?? BellRing" :size="18" /></span>
          <div class="txt">
            <b>{{ i.title }}</b>
            <p v-if="i.body">{{ i.body }}</p>
            <small>{{ time(i.created_at) }}</small>
          </div>
          <span v-if="!i.read" class="unread" aria-label="Не прочитано" />
          <button class="x" aria-label="Удалить" @click.stop="removeItem(i.id)"><X :size="16" /></button>
        </div>
      </div>
    </section>
    <p v-if="!inbox.length" class="muted empty">Здесь появятся оценки, сводки и напоминания. Нажми на запись, чтобы открыть нужную работу или задание.</p>
  </BottomSheet>
</template>

<style scoped>
.tools { display: flex; justify-content: space-between; margin-top: .3rem; }
.tools .tx:disabled { opacity: .4; }
.day h4 { margin: 1rem 0 .4rem .4rem; font-size: .78rem; color: var(--muted); text-transform: uppercase; letter-spacing: .04em; }
.item { align-items: flex-start; }
.ic { flex: none; width: 2.2rem; height: 2.2rem; border-radius: .7rem; background: var(--surface-3); color: var(--muted); display: grid; place-items: center; }
.item.new .ic { color: var(--primary); background: color-mix(in srgb, var(--primary) 14%, transparent); }
.txt b { display: block; font-weight: 500; } .item.new .txt b { font-weight: 700; }
.txt p { margin-top: .15rem; font-size: .88rem; color: var(--muted); white-space: pre-line; overflow-wrap: anywhere; }
.txt small { display: block; margin-top: .2rem; }
.unread { flex: none; width: .55rem; height: .55rem; margin-top: .55rem; border-radius: 50%; background: var(--primary); }
.x { flex: none; color: var(--muted); padding: .35rem; margin: -.1rem -.4rem 0 0; border-radius: .6rem; }
.empty { text-align: center; padding: 2.5rem 1rem; }
</style>
