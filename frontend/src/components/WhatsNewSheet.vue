<script setup lang="ts">
import { onMounted } from 'vue'
import { fact } from '@/lib/facts'
import BottomSheet from '@/components/ui/BottomSheet.vue'
import { CHANGELOG } from '@/changelog'
import { useAuth } from '@/stores/auth'
import { useUi } from '@/stores/ui'

const ui = useUi()
const auth = useAuth()
onMounted(() => { auth.markSeen(); fact('news') }) // показали один раз, дальше само не откроется
</script>

<template>
  <BottomSheet title="Что нового" @close="ui.close()">
    <template #right><button class="tx" @click="ui.close()">Готово</button></template>
    <section v-for="r in CHANGELOG" :key="r.version" class="rel">
      <h4>{{ r.date }}</h4>
      <ul><li v-for="i in r.items" :key="i">{{ i }}</li></ul>
    </section>
  </BottomSheet>
</template>

<style scoped>
.rel { margin-top: 1rem; } h4 { color: var(--muted); font-size: .8rem; text-transform: uppercase; margin-bottom: .5rem; }
ul { margin: 0; padding-left: 1.1rem; display: flex; flex-direction: column; gap: .55rem; }
</style>
