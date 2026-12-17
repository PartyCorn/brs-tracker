// Когда показывать на главной блок с итогами семестра
import { computed } from 'vue'
import { appPrefs } from '@/stores/appPrefs'
import { debugParam } from './debugParam'

/**
 * Окно показа: осенний семестр заканчивается сессией в январе, весенний сессией в июне и начале июля,
 * поэтому блок появляется за пару недель до конца и висит до начала следующего семестра.
 */
export function recapWindow(d = new Date()): string | null {
  const m = d.getMonth() + 1
  const day = d.getDate()
  const y = d.getFullYear()
  if (m === 12 && day >= 10) return 'a' + y
  if (m === 1 || (m === 2 && day <= 15)) return 'a' + (y - 1)
  if ((m === 5 && day >= 25) || m === 6 || (m === 7 && day <= 20)) return 's' + y
  return null
}

// ?recap=1 показывает блок в любое время для проверки, ?recap= возвращает как было
const forced = debugParam('recap')
if (forced) { appPrefs.recapOff = ''; appPrefs.recapSeen = '' }
export const recapId = computed(() => (forced ? 'debug' : recapWindow()))
export const showRecap = computed(() => !!recapId.value && appPrefs.recapOff !== recapId.value)
/** Блок закрыли, а итоги ещё ни разу не открывали из настроек: их там подсвечиваем. */
export const recapHint = computed(() => !!recapId.value && appPrefs.recapOff === recapId.value && appPrefs.recapSeen !== recapId.value)
export const seenRecap = () => { if (recapId.value) appPrefs.recapSeen = recapId.value }
