// Тематическое оформление: лёгкие эффекты по времени года и праздникам
import { computed } from 'vue'
import { appPrefs } from '@/stores/appPrefs'
import { debugParam } from './debugParam'

export type Fx = 'winter' | 'newyear' | 'valentine' | 'spring' | 'summer' | 'autumn' | 'halloween' | 'rain'
export const FX_NAMES: Record<Fx, string> = {
  winter: 'Зима', newyear: 'Новый год', valentine: 'День всех влюблённых', spring: 'Весна',
  summer: 'Лето', autumn: 'Осень', halloween: 'Хеллоуин', rain: 'Дождливый ноябрь',
}

/** Какая тема подходит дате. */
export function fxFor(d: Date): Fx {
  const m = d.getMonth() + 1
  const day = d.getDate()
  const at = (a: number, b: number) => m * 100 + day >= a && m * 100 + day <= b
  if (at(1224, 1231) || at(101, 108)) return 'newyear'
  if (at(210, 214)) return 'valentine'
  if (at(1201, 1223) || at(109, 228)) return 'winter'
  if (at(301, 531)) return 'spring'
  if (at(601, 831)) return 'summer'
  if (at(1023, 1102)) return 'halloween'
  if (at(1115, 1130)) return 'rain'
  return 'autumn'
}

// ?theme=winter включает тему вручную для проверки, ?theme=off отключает, ?theme= сбрасывает
const forced = debugParam('theme')
export const fxDebug = forced && (forced === 'off' || forced in FX_NAMES) ? forced : null
export const activeFx = computed<Fx | null>(() => {
  if (fxDebug) return fxDebug === 'off' ? null : (fxDebug as Fx)
  return appPrefs.fx ? fxFor(new Date()) : null
})
