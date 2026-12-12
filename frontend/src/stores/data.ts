import { defineStore } from 'pinia'
import { computed, ref, watch, type Ref } from 'vue'
import { api } from '@/api'
import { byImportance, calcSubject, kmTaskDates } from '@/lib/calc'
import { cached, flush, save, sync } from '@/lib/offline'
import { useUi } from '@/stores/ui'
import type { Km, KmIn, Subject, SubjectIn, Task, TaskIn } from '@/types'

async function upsert<T extends { id: number }>(list: Ref<T[]>, path: string, body: object, id?: number): Promise<T> {
  const r = id ? await api<T>('PUT', `${path}/${id}`, body) : await api<T>('POST', path, body)
  const i = list.value.findIndex((x) => x.id === r.id)
  if (i >= 0) list.value[i] = r
  else list.value.push(r)
  return r
}

export const taskBody = (t: Task): TaskIn => ({
  subject_id: t.subject_id, km_id: t.km_id, title: t.title, start: t.start, deadline: t.deadline, done: t.done, star: t.star, note: t.note,
  prep: t.prep, lead: t.lead, remind_at: t.remind_at,
})
export const kmBody = (k: Km): KmIn => {
  const { id: _id, prep_eff: _p, ...rest } = k
  return rest
}

/** Все данные пользователя и действия над ними. */
export const useData = defineStore('data', () => {
  const subjects = ref<Subject[]>([])
  const kms = ref<Km[]>([])
  const tasks = ref<Task[]>([])
  const loaded = ref(false)

  // дисциплины со статистикой, самые важные первыми
  const statsList = computed(() =>
    subjects.value.map((subject) => ({ subject, stats: calcSubject(subject, kms.value) })).sort((a, b) => byImportance(a.stats, b.stats)),
  )
  const rank = computed(() => new Map(statsList.value.map((e, i) => [e.subject.id, i])))

  async function load() {
    type D = { subjects: Subject[]; kms: Km[]; tasks: Task[] }
    await flush((m) => useUi().toast(m))
    const local = cached<D | null>('brs.data', null)
    // пока очередь не отправлена, локальная копия новее серверной
    const d = sync.queue.length && local ? local : await api<D>('GET', '/api/data').catch((e) => { if (local) return local; throw e })
    subjects.value = d.subjects
    kms.value = d.kms
    tasks.value = d.tasks
    loaded.value = true
  }

  watch([subjects, kms, tasks], () => save('brs.data', { subjects: subjects.value, kms: kms.value, tasks: tasks.value }), { deep: true })

  const saveSubject = (body: SubjectIn, id?: number) => upsert(subjects, '/api/subjects', body, id)
  async function removeSubject(id: number) {
    await api('DELETE', `/api/subjects/${id}`)
    subjects.value = subjects.value.filter((s) => s.id !== id)
    kms.value = kms.value.filter((k) => k.subject_id !== id)
    tasks.value = tasks.value.filter((t) => t.subject_id !== id)
  }

  const saveTask = (body: TaskIn, id?: number) => upsert(tasks, '/api/tasks', body, id)
  async function removeTask(id: number) {
    await api('DELETE', `/api/tasks/${id}`)
    tasks.value = tasks.value.filter((t) => t.id !== id)
  }

  async function saveKm(body: KmIn, id?: number, opts: { createTask?: boolean } = {}) {
    const old = id ? kms.value.find((k) => k.id === id) : undefined
    const km = await upsert(kms, '/api/kms', body, id)
    if (!old && opts.createTask) {
      await saveTask({ subject_id: km.subject_id, km_id: km.id, title: km.title, ...kmTaskDates(km), done: false, star: false, note: '', prep: km.prep, lead: km.lead, remind_at: null })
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

  async function resetSemester() {
    await api('POST', '/api/reset')
    subjects.value = []
    kms.value = []
    tasks.value = []
  }

  return { loaded, subjects, kms, tasks, statsList, rank, load, saveSubject, removeSubject, saveKm, removeKm, reorderKms, saveTask, removeTask, toggleTask, resetSemester }
})
