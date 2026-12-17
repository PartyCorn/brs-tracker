<script setup lang="ts">
import { Bell } from 'lucide-vue-next'
import { unread } from '@/lib/inbox'
import { useUi } from '@/stores/ui'

const ui = useUi()
</script>

<template>
  <button class="icon-btn bell" :aria-label="unread ? `Уведомления, непрочитанных: ${unread}` : 'Уведомления'" @click="ui.open('inbox')">
    <Bell :size="20" />
    <span v-if="unread" class="dot">{{ unread > 9 ? '9+' : unread }}</span>
  </button>
</template>

<style scoped>
.bell { position: relative; }
.dot { position: absolute; top: -.3rem; right: -.3rem; min-width: 1.2rem; height: 1.2rem; padding: 0 .3rem; border-radius: 99px; background: var(--primary); color: var(--on-primary); font-size: .68rem; font-weight: 700; display: grid; place-items: center; border: 2px solid var(--bg); box-sizing: content-box; }
</style>
