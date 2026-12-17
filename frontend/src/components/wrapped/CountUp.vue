<script setup lang="ts">
// Число, которое «набегает» от нуля, когда слайд становится активным
import { onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps<{ to: number; active: boolean; dec?: number }>()
const shown = ref(0)
let raf = 0
const fmt = (n: number) => n.toLocaleString('ru', { maximumFractionDigits: props.dec ?? 0, minimumFractionDigits: 0 })

watch(() => props.active, (on) => {
  cancelAnimationFrame(raf)
  if (!on) { shown.value = 0; return }
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) { shown.value = props.to; return }
  const t0 = performance.now()
  const tick = (t: number) => {
    const p = Math.min(1, (t - t0 - 250) / 1200)
    shown.value = p <= 0 ? 0 : props.to * (1 - Math.pow(1 - p, 3))
    if (p < 1) raf = requestAnimationFrame(tick)
    else shown.value = props.to
  }
  raf = requestAnimationFrame(tick)
}, { immediate: true })
onBeforeUnmount(() => cancelAnimationFrame(raf))
</script>

<template><span class="cu">{{ fmt(shown) }}</span></template>

<style>.cu { font-variant-numeric: tabular-nums; }</style>
