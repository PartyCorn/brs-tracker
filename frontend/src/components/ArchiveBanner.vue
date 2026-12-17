<script setup lang="ts">
import { Archive } from 'lucide-vue-next'
import { useData } from '@/stores/data'

const data = useData()
</script>

<template>
  <div v-if="data.viewing !== null" class="arch">
    <Archive :size="18" class="ic" />
    <div><b>{{ data.viewName }}</b><small>Прошлый семестр: изменения сохранятся в нём</small></div>
    <button class="tx" @click="data.view(null)">К текущему</button>
  </div>
</template>

<style scoped>
.arch { display: flex; align-items: center; gap: .7rem; margin-bottom: .9rem; padding: .7rem .9rem; border-radius: 1rem; background: var(--surface-2); border: 1px dashed var(--muted); }
.arch div { flex: 1; min-width: 0; } .arch b { display: block; } .arch small { display: block; }
.ic { flex: none; color: var(--muted); }
.tx { flex: none; padding: .4rem .5rem; }
</style>
