<script setup lang="ts">
import { CircleCheck, Flame, Hourglass, Plus, Settings } from 'lucide-vue-next'
import { computed } from 'vue'
import ArchiveBanner from '@/components/ArchiveBanner.vue'
import BellButton from '@/components/BellButton.vue'
import RecapCard from '@/components/RecapCard.vue'
import { recapHint } from '@/lib/recapPromo'
import NewsCards from '@/components/NewsCards.vue'
import NowCard from '@/components/NowCard.vue'
import { appPrefs } from '@/stores/appPrefs'
import InstallBanner from '@/components/InstallBanner.vue'
import SubjectTile from '@/components/subjects/SubjectTile.vue'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'

const data = useData()
const ui = useUi()
const closed = computed(() => data.statsList.filter((e) => e.stats.secured).length)
const hot = computed(() => data.statsList.filter((e) => !e.stats.secured && e.stats.hot).length)
const working = computed(() => data.statsList.length - closed.value - hot.value)
</script>

<template>
  <div class="page">
    <header class="page-head">
      <h1>Дисциплины<span class="count">{{ data.subjects.length }}</span></h1>
      <div class="acts"><BellButton /><button class="icon-btn hintdot" aria-label="Настройки" @click="ui.open('settings')"><Settings :size="20" /><i v-if="recapHint" /></button></div>
    </header>
    <ArchiveBanner />
    <RecapCard />
    <NewsCards />
    <InstallBanner />
    <div class="counters">
      <div class="card"><Flame :size="18" class="bad" /><b>{{ hot }}</b><small>делать всё</small></div>
      <div class="card"><Hourglass :size="18" class="muted" /><b>{{ working }}</b><small>в работе</small></div>
      <div class="card"><CircleCheck :size="18" class="ok" /><b>{{ closed }}</b><small>закрыто</small></div>
    </div>
    <NowCard v-if="appPrefs.now && data.viewing === null" />
    <div class="grid">
      <SubjectTile v-for="e in data.statsList" :key="e.subject.id" :subject="e.subject" :stats="e.stats" />
      <button class="add" @click="ui.open('subjectForm')"><Plus :size="28" /><span>Дисциплина</span></button>
    </div>
  </div>
</template>

<style scoped>
.hintdot { position: relative; }
.hintdot i { position: absolute; top: .45rem; right: .45rem; width: .55rem; height: .55rem; border-radius: 50%; background: var(--primary); border: 2px solid var(--bg); box-sizing: content-box; }
.acts { display: flex; gap: .5rem; }
.counters { display: grid; grid-template-columns: repeat(3, 1fr); gap: .6rem; margin-bottom: 1rem; }
.counters .card { padding: .7rem .8rem; display: grid; grid-template-columns: auto 1fr; align-items: center; gap: 0 .5rem; }
.counters b { font-size: 1.4rem; text-align: right; } .counters small { grid-column: 1 / -1; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: .75rem; }
.add { min-height: 10.5rem; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: .3rem; border: 2px dashed var(--line); border-radius: 1.2rem; color: var(--muted); font-weight: 600; }
</style>
