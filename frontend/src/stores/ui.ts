import { defineStore } from 'pinia'
import { ref } from 'vue'

export type Tab = 'subjects' | 'tasks' | 'events'
export type SheetName = 'subject' | 'subjectForm' | 'kmForm' | 'taskForm' | 'picker' | 'settings' | 'eventsSettings' | 'notify' | 'pulse' | 'whatsNew' | 'password' | 'users' | 'wrapped' | 'awards' | 'inbox' | 'semesters' | 'eventForm'
export interface Sheet { id: number; name: SheetName; props: Record<string, any>; leaving?: boolean }

/** Состояние интерфейса: вкладка, стопка шторок, уведомление. */
export const useUi = defineStore('ui', () => {
  const tab = ref<Tab>('subjects')
  const stack = ref<Sheet[]>([])
  const toastMsg = ref('')
  const toastAct = ref<{ label: string; run: () => unknown } | null>(null)
  const toastErr = ref(false)
  const awards = ref<{ icon: string; name: string; how: string }[]>([]) // очередь на показ
  const celebrate = (list: typeof awards.value) => { awards.value.push(...list) }
  let seq = 0
  let skip = 0
  let timer = 0

  // каждая шторка занимает запись в истории, поэтому «Назад» на телефоне закрывает именно её
  function open(name: SheetName, props: Record<string, any> = {}) {
    stack.value.push({ id: ++seq, name, props })
    history.pushState({ sheet: seq }, '')
  }
  /** Подменяет верхнюю шторку другой, не трогая историю (форма создания становится карточкой). */
  function replace(name: SheetName, props: Record<string, any> = {}) {
    stack.value.pop()
    stack.value.push({ id: ++seq, name, props })
    history.replaceState({ sheet: seq }, '')
  }
  /** Верхняя шторка уезжает вниз и только потом исчезает. */
  function drop() {
    const s = [...stack.value].reverse().find((x) => !x.leaving)
    if (!s) return false
    s.leaving = true
    window.setTimeout(() => { stack.value = stack.value.filter((x) => x.id !== s.id) }, 240)
    return true
  }
  /** Закрывает все шторки разом и ждёт, пока история браузера откатится. */
  async function closeAll() {
    const live = stack.value.filter((x) => !x.leaving)
    if (!live.length) return
    live.forEach((x) => { x.leaving = true })
    window.setTimeout(() => { stack.value = stack.value.filter((x) => !live.includes(x)) }, 240)
    skip++
    await new Promise<void>((ok) => {
      const t = window.setTimeout(ok, 500)
      window.addEventListener('popstate', () => { clearTimeout(t); ok() }, { once: true })
      history.go(-live.length)
    })
  }
  function close() {
    if (!drop()) return
    skip++
    history.back()
  }
  window.addEventListener('popstate', () => {
    if (skip > 0) { skip--; return }
    drop()
  })

  /** Короткое сообщение; с action можно нажать кнопку, не закрывая текущий экран. */
  function toast(msg: string, action?: { label: string; run: () => unknown }, error = false) {
    toastMsg.value = msg
    toastErr.value = error
    toastAct.value = action ?? null
    clearTimeout(timer)
    timer = window.setTimeout(() => { toastMsg.value = ''; toastAct.value = null }, action ? 6000 : 3000)
  }
  function runToast() {
    const a = toastAct.value
    toastMsg.value = ''; toastAct.value = null
    clearTimeout(timer)
    a?.run()
  }
  return { tab, stack, toastMsg, toastAct, toastErr, runToast, awards, celebrate, open, replace, close, closeAll, toast }
})
