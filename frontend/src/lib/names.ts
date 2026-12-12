// Фамилии проверяющих: как показывать коротко и читаемо.

/** «Иванов Иван Иванович» → «Иванов И.И.», «Иванов И.И.» остаётся как есть. */
export function shortName(name: string): string {
  const words = (name || '').trim().split(/\s+/).filter(Boolean)
  if (words.length < 2) return name
  const initials = words.slice(1, 3).map((w) => (w.includes('.') ? w.replace(/\s+/g, '') : w[0].toUpperCase() + '.'))
  return [words[0], ...initials].join(' ')
}
