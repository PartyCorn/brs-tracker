<script setup lang="ts">
import { ChevronRight, Trophy, X } from 'lucide-vue-next'
import { computed } from 'vue'
import { recapId, showRecap } from '@/lib/recapPromo'
import { semesterLabel } from '@/lib/wrapped'
import { appPrefs } from '@/stores/appPrefs'
import { useData } from '@/stores/data'
import { useUi } from '@/stores/ui'

const data = useData()
const ui = useUi()
const show = computed(() => showRecap.value && data.viewing === null && data.subjects.length > 0)
// название семестра по окну показа: в январе это всё ещё осенний
const label = computed(() => {
  const id = recapId.value
  if (!id || id === 'debug') return semesterLabel()
  const y = Number(id.slice(1))
  return id[0] === 'a' ? `Осенний семестр ${y}/${String(y + 1).slice(2)}` : `Весенний семестр ${y - 1}/${String(y).slice(2)}`
})
function hide() {
  appPrefs.recapOff = recapId.value ?? ''
  ui.toast('Итоги остались в настройках')
}
</script>

<template>
  <div v-if="show" class="recap" role="button" tabindex="0" @click="ui.open('wrapped')" @keydown.enter="ui.open('wrapped')">
    <span class="ic"><Trophy :size="20" /></span>
    <div class="t"><b>Итоги семестра готовы</b><small>{{ label }}: цифры, рейтинг и титул</small></div>
    <ChevronRight :size="18" class="go" />
    <button class="x" aria-label="Скрыть итоги" @click.stop="hide"><X :size="14" /></button>
  </div>
</template>

<style scoped>
.recap { position: relative; display: flex; align-items: center; gap: .8rem; margin-bottom: .9rem; padding: .75rem 2.4rem .75rem .8rem; border-radius: 1.2rem; background: #101114; color: #f5f3ee; cursor: pointer; overflow: hidden; animation: pop .45s cubic-bezier(.2, .8, .2, 1) both; }
.recap::before, .recap::after { content: ''; position: absolute; right: -2rem; top: -2.6rem; width: 7rem; height: 7rem; border-radius: 50%; border: 2px solid rgba(215, 255, 58, .16); }
.recap::after { right: -.2rem; top: -3.6rem; width: 5rem; height: 5rem; }
.recap:active { transform: scale(.985); }
.ic { flex: none; display: grid; place-items: center; width: 2.5rem; height: 2.5rem; border-radius: .8rem; background: #d7ff3a; color: #101114; }
.t { flex: 1; min-width: 0; }
.t b { display: block; font-weight: 800; letter-spacing: -.01em; }
.t small { display: block; margin-top: .1rem; color: rgba(245, 243, 238, .62); font-size: .78rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.go { flex: none; color: #d7ff3a; }
.x { position: absolute; top: .35rem; right: .35rem; padding: .35rem; border-radius: 50%; color: rgba(245, 243, 238, .55); }
.x:active { background: rgba(255, 255, 255, .1); }
@keyframes pop { from { opacity: 0; transform: translateY(.6rem) scale(.98); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: reduce) { .recap { animation: none; } }
</style>
