<script setup lang="ts">
// Предложение поставить сайт как приложение. Появляется не сразу, после отказа реже
import { Download, Share, X } from 'lucide-vue-next'
import { ref } from 'vue'
import { canOffer, install, isIos, pwa, snooze } from '@/lib/pwa'

const shown = ref(canOffer())
const steps = ref(false)

async function go() {
  if (!pwa.event) { steps.value = !steps.value; return }
  if (await install()) shown.value = false
}
const close = () => { snooze(); shown.value = false }
</script>

<template>
  <div v-if="shown" class="card ban">
    <div class="row">
      <Download :size="22" class="ic" />
      <div class="txt"><span class="lb">Поставить на главный экран</span><small>Откроется как обычное приложение, без адресной строки.</small></div>
      <button class="x" aria-label="Закрыть" @click="close"><X :size="18" /></button>
    </div>
    <p v-if="steps && isIos" class="steps">Нажми <Share :size="14" /> «Поделиться» в Safari, затем «На экран Домой».</p>
    <p v-else-if="steps" class="steps">Открой меню браузера и выбери «Установить приложение» или «Добавить на главный экран».</p>
    <button class="btn primary go" @click="go">{{ pwa.event ? 'Установить' : 'Как установить' }}</button>
  </div>
</template>

<style scoped>
.ban { margin-bottom: 1rem; padding-bottom: .8rem; }
.ic { color: var(--primary); flex: none; }
.x { color: var(--muted); padding: .3rem; }
.steps { margin: 0 1rem .6rem; font-size: .85rem; color: var(--muted); }
.go { display: flex; width: calc(100% - 2rem); margin: 0 auto; }
</style>
