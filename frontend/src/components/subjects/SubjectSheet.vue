<script setup lang="ts">
import { CalendarClock, ExternalLink, Pencil, Plus } from 'lucide-vue-next'
import { computed } from 'vue'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import { CFG, GOAL_LABEL, TOTAL } from '@/config'
import { r2 } from '@/lib/calc'
import { EV_NAMES, evLeft, evLeftText, evTone, evWhen, needPoints } from '@/lib/subjectEvents'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'
import KmList from './KmList.vue'
import ScoreBar from './ScoreBar.vue'
import ScoreLegend from './ScoreLegend.vue'

const p = defineProps<{ id: number }>()
const data = useData()
const ui = useUi()
const entry = computed(() => data.statsList.find((e) => e.subject.id === p.id))
const left = (thr: number) => { const d = r2(thr - entry.value!.stats.now); return d > 0 ? `ещё ${d}` : 'набрано' }
const toGoal = computed(() => {
  const g = entry.value!.subject.goal
  return g === '45' ? `до 4: ${left(CFG.thr['4'])}, до 5: ${left(CFG.thr['5'])}` : left(entry.value!.stats.thr)
})
// консультации, зачёты, курсовые, экзамены: показываем ещё не прошедшие (и прошедшие в последние три дня)
const events = computed(() => data.eventsOf(p.id).filter((e) => evLeft(e) >= -3).map((e) => ({
  e, need: entry.value ? needPoints(e.kind, entry.value.subject, entry.value.stats) : null,
})))
// связана с Пульсом, но работ СДО Пульс не прислал: смотреть нечего, показываем текущий контроль
const noPulseKms = computed(() => {
  const e = entry.value
  return !!e?.subject.pulse_id && !e.stats.kms.some((k) => k.pulse_id)
})
</script>

<template>
  <BottomSheet :title="entry ? entry.subject.name : ''" @close="ui.close()">
    <template #left><button class="tx" @click="ui.open('subjectForm', { id })"><Pencil :size="16" />Изменить</button></template>
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <template v-if="entry">
      <div class="meta">
        <span class="chip">{{ entry.subject.kind }}</span>
        <span class="chip">Цель: {{ GOAL_LABEL[entry.subject.goal] }}</span>
        <span v-if="entry.subject.pulse_id" class="chip">из Пульса</span>
        <button class="chip addev" @click="ui.open('eventForm', { subjectId: id })"><Plus :size="12" />Событие</button>
        <a v-if="entry.subject.pulse_url" class="chip link" :href="entry.subject.pulse_url" target="_blank" rel="noreferrer" @click.stop><ExternalLink :size="12" />Курс в СДО</a>
      </div>
      <p class="status" :class="entry.stats.tone">{{ entry.stats.text }}</p>
      <div class="head"><span class="muted">БРС</span><b>{{ r2(entry.stats.now) }} <small>из {{ TOTAL }}<template v-if="entry.stats.expected"> (с проверкой будет {{ r2(entry.stats.now + entry.stats.expected) }})</template></small></b></div>
      <ScoreBar :subject="entry.subject" :stats="entry.stats" />
      <ScoreLegend :stats="entry.stats" />
      <div class="cards">
        <div class="card box"><small>До цели</small><b>{{ toGoal }}</b></div>
        <div class="card box"><small>Допуск 75% работ</small><b>{{ entry.stats.passed }} из {{ entry.stats.need }}<template v-if="entry.stats.access !== 'ok'"> · запас {{ Math.max(entry.stats.slack, 0) }}</template></b></div>
      </div>
      <section v-if="events.length" class="fg evs">
        <h4>Ближайший контроль</h4>
        <button v-for="x in events" :key="x.e.id" class="evrow" :class="`t-${evTone(x.e) || 'none'}`" @click="ui.open('eventForm', { id: x.e.id })">
          <CalendarClock :size="18" class="ic" />
          <span class="t"><b>{{ EV_NAMES[x.e.kind] }} · {{ evWhen(x.e) }}</b><small v-if="x.need">{{ x.need.text }}</small></span>
          <span class="cd">{{ evLeftText(x.e) }}</span>
        </button>
      </section>
      <section class="fg">
        <h4>Контрольные мероприятия</h4>
        <p v-if="noPulseKms" class="pulse-note">
          В Пульсе нет данных о КМ<template v-if="entry.subject.pulse_ctl != null && entry.subject.pulse_ctl > 0">
            · текущий контроль: {{ r2(entry.subject.pulse_ctl) }} б</template>
        </p>
        <KmList :kms="entry.stats.kms" @open="(k) => ui.open('kmForm', { subjectId: id, id: k })" @add="ui.open('kmForm', { subjectId: id })" @reorder="data.reorderKms" />
      </section>
    </template>
  </BottomSheet>
</template>

<style scoped>
.meta { display: flex; gap: .4rem; margin-top: .4rem; flex-wrap: wrap; }
.meta .chip.link { display: inline-flex; align-items: center; gap: .25rem; color: var(--primary); text-decoration: none; }
.status { margin-top: .7rem; font-weight: 600; }
.status.ok { color: var(--ok); } .status.warn { color: var(--warn); } .status.bad { color: var(--danger); }
.head { display: flex; justify-content: space-between; align-items: baseline; margin-top: .8rem; } .head b { font-size: 1.3rem; }
.cards { display: flex; gap: .7rem; margin-top: 1rem; }
.box { flex: 1; padding: .8rem 1rem; } .box small { display: block; } .box b { font-size: .98rem; }
.evs { margin-bottom: 1rem; }
.evrow { width: 100%; display: flex; align-items: center; gap: .6rem; padding: .55rem .75rem; margin-bottom: .35rem; text-align: left; background: var(--surface); border: 1px solid var(--line); border-radius: .9rem; }
.evrow .ic { color: var(--muted); flex: none; }
.evrow .t { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.25; }
.evrow .t b { font-size: .9rem; } .evrow .t small { color: var(--muted); font-size: .76rem; }
.evrow .cd { flex: none; font-size: .8rem; font-weight: 700; color: var(--muted); }
.evrow.t-warn .cd, .evrow.t-warn .ic { color: var(--warn); } .evrow.t-bad .cd, .evrow.t-bad .ic { color: var(--warn); }
.addev { border: 1px dashed var(--line); background: transparent; font-weight: 600; }
.pulse-note { margin: 0 0 .5rem; font-size: .82rem; color: var(--muted); }
</style>
