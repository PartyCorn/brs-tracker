export type Kind = 'ЭКЗ' | 'ЗД' | 'ЗАЧ'
export type Goal = 'z' | '3' | '4' | '5' | '45'
export type KmStatus = 'open' | 'done' | 'missed' | 'wait'
/** Как готовиться: авто (определяется по названию и баллам), обычное, большое (начать заранее), только на паре. */
export type Prep = 'auto' | 'normal' | 'big' | 'class'

export interface Subject {
  id: number
  name: string
  kind: Kind
  goal: Goal
  att: number
  ach: number
  exam: number | null
  exam_bonus: number
  need_all: boolean
  color: string
  muted: boolean
  pulse_id: string // связана с Пульсом МИРЭА
  pulse_ctl: number | null // текущий контроль по Пульсу, когда работ СДО нет
  pulse_url: string // курс СДО этой дисциплины
}
export type SubjectIn = Omit<Subject, 'id' | 'pulse_id' | 'pulse_ctl' | 'pulse_url'>

/** Контрольное мероприятие. window_* это срок сдачи, deadline это когда я хочу сдать. */
export interface Km {
  id: number
  subject_id: number
  title: string
  max_points: number
  min_points: number
  got: number | null
  window_start: string | null
  window_end: string | null
  deadline: string | null
  status: KmStatus
  counts: boolean
  pos: number
  prep: Prep
  prep_eff: Exclude<Prep, 'auto'> // что получилось после автоопределения, считает сервер
  lead: number | null // для большого: за сколько дней начать, пусто значит как в настройках
  retake: boolean // завалено, но можно переписать
  pulse_id: string // работа СДО в Пульсе
  pulse_url: string // страница работы в СДО
  grader: string // кто проверил в Пульсе
  checked_at: string | null // когда поставили оценку
  feedback: string // комментарий проверяющего
  wait_since: string | null // с какого дня ждёт оценку
  deadline_auto: boolean // срок «хочу сдать» поставлен по расписанию Пульса
}
export type KmIn = Omit<Km, 'id' | 'prep_eff' | 'pulse_id' | 'pulse_url' | 'grader' | 'checked_at' | 'feedback' | 'wait_since' | 'deadline_auto'>

export interface Task {
  id: number
  subject_id: number | null
  km_id: number | null
  title: string
  start: string | null
  deadline: string | null
  done: boolean
  star: boolean
  note: string
  prep: Prep
  prep_eff: Exclude<Prep, 'auto'>
  lead: number | null
  remind_at: string | null // местное время YYYY-MM-DDTHH:MM
  event_id: number | null // к консультации, зачёту или экзамену: срок идёт за датой события
  created_at: string
  updated_at: string
}
export type TaskIn = Omit<Task, 'id' | 'created_at' | 'updated_at' | 'prep_eff'>

/** Консультация, зачёт или экзамен дисциплины: дату берёт расписание Пульса, человек может поправить. */
export type EvKind = 'consult' | 'credit' | 'course' | 'exam'
export interface SubjectEvent {
  id: number
  subject_id: number
  kind: EvKind
  day: string
  time: string // HH:MM или пусто
  room: string
  auto: boolean // дата из расписания
}
export type SubjectEventIn = Omit<SubjectEvent, 'id' | 'auto'>

/** Дисциплина Пульса из последней синхронизации и что с ней делать. */
export interface PulseDiscipline {
  id: string
  name: string
  short: string // как назвать, если создавать новую
  kms: number // сколько работ СДО нашёл Пульс
  ctl: number // текущий контроль
  url: string // курс СДО
  link: string // '' — ещё не выбрано, skip или id своей дисциплины
  suggest: string // что предложить: new или id похожей дисциплины
}

/** Подключение к Пульсу МИРЭА: вход, автосинхронизация и что уже связано. */
export interface PulseState {
  status: 'off' | 'code' | 'ok' | 'error'
  need_code: boolean
  login: string
  message: string
  auto: boolean
  scores: boolean
  push_changes: boolean
  every_min: number
  last_sync: string | null
  subjects: number // сколько дисциплин связано
  kms: number // сколько КМ связано
  disciplines: PulseDiscipline[] // что видел Пульс в прошлый раз
  hidden_kms: number // удалённые работы СДО
}

export interface Party { awards: string[]; closed: number[] }
export interface User { login: string; admin: boolean; owner: boolean; seen_version: string; party?: Party | null }

export interface Opt {
  value: string | number | null
  label: string
  hint?: string
  group?: string
}

export interface NotifPrefs {
  enabled: boolean
  digest_time: string
  tz: string
  weekends: boolean
  skip_secured: boolean
  big_lead: number
  evening: boolean
  evening_time: string
  wait_days: number
  ev_on: boolean // консультации, зачёты и экзамены
  ev_consult: boolean
  ev_credit: boolean
  ev_exam: boolean
  ev_lead: string // за сколько дней, через запятую
  overload: boolean
  devices: number
  mute_until?: string | null
}

/** Архивный семестр. Текущий отдельно не хранится. */
export interface Semester { id: number; name: string; archived_at: string; subjects: number; kms: number }

/** Куда ведёт уведомление. */
export interface Target { to: 'km' | 'task' | 'tab' | 'pulse' | 'inbox'; subject?: number; km?: number; task?: number; tab?: 'subjects' | 'tasks' | 'events' }
export interface InboxItem { id: number; title: string; body: string; kind: string; target: Target | Record<string, never>; read: boolean; created_at: string }
