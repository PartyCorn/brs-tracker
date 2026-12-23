import { defineStore } from 'pinia'
import { computed, ref, watch, type Ref } from 'vue'
import { api } from '@/api'
import { byImportance, calcSubject, kmBad, kmTaskDates } from '@/lib/calc'
import { cached, flush, save, sync } from '@/lib/offline'
import { useUi } from '@/stores/ui'
import { fact, facts } from '@/lib/facts'
import type { Km, KmIn, Semester, Subject, SubjectEvent, SubjectEventIn, SubjectIn, Task, TaskIn } from '@/types'

async function upsert<T extends { id: number }>(list: Ref<T[]>, path: string, body: object, id?: number, query = ''): Promise<T> {
  const r = id ? await api<T>('PUT', `${path}/${id}`, body) : await api<T>('POST', path + query, body)
  const i = list.value.findIndex((x) => x.id === r.id)
  if (i >= 0) list.value[i] = r
  else list.value.push(r)
  return r
}

export const taskBody = (t: Task): TaskIn => ({
  subject_id: t.subject_id, km_id: t.km_id, title: t.title, start: t.start, deadline: t.deadline, done: t.done, star: t.star, note: t.note,
  prep: t.prep, lead: t.lead, remind_at: t.remind_at, event_id: t.event_id,
})
export const kmBody = (k: Km): KmIn => {
  const { id: _id, prep_eff: _p, deadline_auto: _a, ...rest } = k
  return rest
}

/** Все данные пользователя и действия над ними. */
export const useData = defineStore('data', () => {
  const subjects = ref<Subject[]>([])
  const kms = ref<Km[]>([])
  const tasks = ref<Task[]>([])
  const loaded = ref(false)
  const events = ref<SubjectEvent[]>([]) // консультации, зачёты и экзамены дисциплин
  const semesters = ref<Semester[]>(cached<Semester[]>('brs.sems', [])) // прошлые семестры
  const viewing = ref<number | null>(null) // null: текущий семестр, иначе id архивного
  const viewName = computed(() => semesters.value.find((x) => x.id === viewing.value)?.name ?? '')
  // новое создаётся в том семестре, который открыт
  const inSem = () => (viewing.value !== null ? `?sem=${viewing.value}` : '')

  // дисциплины со статистикой, самые важные первыми
  const statsList = computed(() =>
    subjects.value.map((subject) => ({ subject, stats: calcSubject(subject, kms.value) })).sort((a, b) => byImportance(a.stats, b.stats)),
  )
  const rank = computed(() => new Map(statsList.value.map((e, i) => [e.subject.id, i])))

  // КМ вышла из ожидания с баллом: если ждали две недели и больше, это «Дождался»
  function noticeWaited(prev: Km[], next: Km[]) {
    const was = new Map(prev.filter((k) => k.status === 'wait' && k.wait_since).map((k) => [k.id, k.wait_since as string]))
    for (const k of next) {
      const since = was.get(k.id)
      if (since && k.status !== 'wait' && k.got !== null && (Date.now() - new Date(since).getTime()) / 864e5 >= 14) fact('waited')
    }
  }
  // правки в прошлом семестре
  const touch = () => { if (viewing.value !== null) fact('rat') }

  async function load() {
    type D = { subjects: Subject[]; kms: Km[]; tasks: Task[]; events?: SubjectEvent[] }
    const queued = sync.queue.length
    await flush((m) => useUi().toast(m))
    if (queued && !sync.queue.length) fact('offline') // правки, сделанные без сети, дошли до сервера
    const local = cached<D | null>('brs.data', null)
    // архив всегда берём с сервера: копия на устройстве только у текущего семестра
    // пока очередь не отправлена, локальная копия новее серверной
    const d = viewing.value !== null ? await api<D>('GET', `/api/data?sem=${viewing.value}`) : sync.queue.length && local ? local : await api<D>('GET', '/api/data').catch((e) => { if (local) return local; throw e })
    if (viewing.value === null) noticeWaited(kms.value, d.kms)
    subjects.value = d.subjects
    kms.value = d.kms
    tasks.value = d.tasks
    events.value = d.events ?? []
    loaded.value = true
  }

  async function loadSemesters() {
    try { semesters.value = await api<Semester[]>('GET', '/api/semesters'); save('brs.sems', semesters.value) } catch { /* без сети остаётся прежний список */ }
  }
  /** Открывает архивный семестр или возвращает к текущему (null). */
  async function view(id: number | null) {
    if (id === viewing.value) return
    const prev = viewing.value
    viewing.value = id
    if (id !== null) fact('time')
    try { await load() } catch (e) { viewing.value = prev; throw e }
  }

  watch([subjects, kms, tasks, events], () => viewing.value === null && save('brs.data', { subjects: subjects.value, kms: kms.value, tasks: tasks.value, events: events.value }), { deep: true })

  const saveSubject = (body: SubjectIn, id?: number) => (touch(), upsert(subjects, '/api/subjects', body, id, inSem()))
  async function removeSubject(id: number) {
    touch()
    await api('DELETE', `/api/subjects/${id}`)
    subjects.value = subjects.value.filter((s) => s.id !== id)
    kms.value = kms.value.filter((k) => k.subject_id !== id)
    tasks.value = tasks.value.filter((t) => t.subject_id !== id)
  }

  const saveTask = (body: TaskIn, id?: number) => (touch(), upsert(tasks, '/api/tasks', body, id, inSem()))
  async function removeTask(id: number) {
    touch()
    await api('DELETE', `/api/tasks/${id}`)
    tasks.value = tasks.value.filter((t) => t.id !== id)
  }

  async function saveKm(body: KmIn, id?: number, opts: { createTask?: boolean } = {}) {
    const old = id ? kms.value.find((k) => k.id === id) : undefined
    const before = old && { got: old.got, bad: kmBad(old) }
    const prevList = old ? [{ ...old }] : []
    touch()
    const km = await upsert(kms, '/api/kms', body, id)
    noticeWaited(prevList, [km])
    if (before?.bad && before.got !== null && km.got !== null && km.got > before.got) fact('redo')
    if (!old && opts.createTask) {
      await saveTask({ subject_id: km.subject_id, km_id: km.id, title: km.title, ...kmTaskDates(km), done: false, star: false, note: '', prep: km.prep, lead: km.lead, remind_at: null, event_id: null })
    }
    if (old) {
      // связанные задачи подтягивают сроки, статус и подготовку КМ
      const a = kmTaskDates(old)
      const b = kmTaskDates(km)
      const datesChanged = a.start !== b.start || a.deadline !== b.deadline
      const prepChanged = old.prep !== km.prep || old.lead !== km.lead
      for (const t of tasks.value.filter((t) => t.km_id === km.id)) {
        const dates = !t.done && datesChanged ? b : { start: t.start, deadline: t.deadline }
        const done = old.status !== km.status ? km.status === 'done' || km.status === 'wait' : t.done
        const prep = prepChanged ? { prep: km.prep, lead: km.lead } : { prep: t.prep, lead: t.lead }
        if (dates.start !== t.start || dates.deadline !== t.deadline || done !== t.done || prep.prep !== t.prep || prep.lead !== t.lead) {
          await saveTask({ ...taskBody(t), ...dates, ...prep, done }, t.id)
        }
      }
    }
    return km
  }
  async function removeKm(id: number) {
    touch()
    await api('DELETE', `/api/kms/${id}`)
    kms.value = kms.value.filter((k) => k.id !== id)
    tasks.value.forEach((t) => { if (t.km_id === id) t.km_id = null })
  }
  async function reorderKms(ids: number[]) {
    ids.forEach((id, i) => { const k = kms.value.find((x) => x.id === id); if (k) k.pos = i })
    await api('PUT', '/api/kms/order', { ids })
  }

  async function toggleTask(t: Task) {
    await saveTask({ ...taskBody(t), done: !t.done }, t.id)
    const km = kms.value.find((k) => k.id === t.km_id)
    if (!km) return
    // КМ не отмечаем сами: открываем её, чтобы выбрать статус и вписать баллы
    if (!t.done && km.status === 'open') useUi().open('kmForm', { subjectId: km.subject_id, id: km.id, preset: 'done' })
    else if (t.done && km.status === 'done' && km.got === null) await saveKm({ ...kmBody(km), status: 'open' }, km.id)
  }

  /** Консультация, зачёт или экзамен: у дисциплины одно событие каждого вида, повтор правит имеющееся. */
  async function saveEvent(body: SubjectEventIn, id?: number) {
    const was = id ? events.value.find((e) => e.id === id)?.day : undefined
    const saved = await api<SubjectEvent>(id ? 'PUT' : 'POST', id ? `/api/events/${id}` : '/api/events', body)
    if (was && was !== saved.day) tasks.value.forEach((t) => { // задачи к событию едут за его датой, как на сервере
      if (t.event_id !== id) return
      if (t.deadline === was) t.deadline = saved.day
      if (t.start === was) t.start = saved.day
    })
    const i = events.value.findIndex((e) => e.id === saved.id)
    if (i >= 0) events.value.splice(i, 1, saved)
    else events.value.push(saved)
    events.value.sort((a, b) => (a.day < b.day ? -1 : a.day > b.day ? 1 : a.id - b.id))
    return saved
  }
  async function removeEvent(id: number) {
    await api('DELETE', `/api/events/${id}`)
    events.value = events.value.filter((e) => e.id !== id)
    tasks.value.forEach((t) => { if (t.event_id === id) t.event_id = null })
  }
  const eventsOf = (subjectId: number) => events.value.filter((e) => e.subject_id === subjectId)

  /** Новый семестр: текущие данные уходят в архив, список становится пустым. */
  async function resetSemester() {
    await api('POST', '/api/reset')
    subjects.value = []
    kms.value = []
    tasks.value = []
    events.value = []
    await loadSemesters()
  }
  async function renameSemester(id: number, name: string) {
    const r = await api<Semester>('PUT', `/api/semesters/${id}`, { name })
    const i = semesters.value.findIndex((x) => x.id === id)
    if (i >= 0) semesters.value[i] = r
    save('brs.sems', semesters.value)
  }
  /** Семестр становится текущим, прежний текущий уходит в архив. */
  async function restoreSemester(id: number) {
    await api('POST', `/api/semesters/${id}/restore`)
    fact('time')
    fact(facts.value.includes('restore1') ? 'restore2' : 'restore1')
    viewing.value = null
    await load()
    await loadSemesters()
  }
  async function removeSemester(id: number) {
    await api('DELETE', `/api/semesters/${id}`)
    if (viewing.value === id) await view(null)
    await loadSemesters()
  }

  return { loaded, events, saveEvent, removeEvent, eventsOf, semesters, viewing, viewName, loadSemesters, view, renameSemester, restoreSemester, removeSemester, subjects, kms, tasks, statsList, rank, load, saveSubject, removeSubject, saveKm, removeKm, reorderKms, saveTask, removeTask, toggleTask, resetSemester }
})
