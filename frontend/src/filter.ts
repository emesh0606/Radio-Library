/** 録音一覧の絞り込みと、選択肢の件数を計算する。 */

import { toKey } from './format'
import type { Recording } from './types'

export interface Filters {
  keyword: string
  station: string
  program: string
  person: string
  year: string
  month: string
  status: string
}

export type SortOrder = 'new' | 'old' | 'program' | 'long'

export interface Option {
  value: string
  label: string
  count: number
}

export const EMPTY_FILTERS: Filters = {
  keyword: '',
  station: '',
  program: '',
  person: '',
  year: '',
  month: '',
  status: '',
}

/** キーワード検索の対象をつなげる。元の表記も含め、どの書き方でも見つかるようにする。 */
export function searchTextOf(recording: Recording): string {
  const people = recording.performers.flatMap((person) => [person.name, ...person.raws])
  // 項目をまたいだ偶然の一致を防ぐため、改行で区切る
  return [recording.station, recording.program, ...people]
    .map(toKey)
    .join('\n')
}

/** 年月の条件に合うか。年と月は、同じ1つの年月の中で両方合う必要がある。 */
function _matchesMonth(recording: Recording, year: string, month: string): boolean {
  if (!year && !month) return true
  return recording.months.some(
    (value) => (!year || value.startsWith(year)) && (!month || value.endsWith(`-${month}`)),
  )
}

/** すべての条件に合う録音を返す。 */
export function applyFilters(
  recordings: Recording[],
  searchTexts: Map<number, string>,
  filters: Filters,
): Recording[] {
  const words = filters.keyword.split(/\s+/).map(toKey).filter(Boolean)
  return recordings.filter(
    (r) =>
      words.every((word) => searchTexts.get(r.id)?.includes(word)) &&
      (!filters.station || r.station === filters.station) &&
      (!filters.program || r.programKey === filters.program) &&
      (!filters.person || r.performers.some((p) => String(p.id) === filters.person)) &&
      _matchesMonth(r, filters.year, filters.month) &&
      (!filters.status || r.status === filters.status),
  )
}

/** 一覧を並べ替える。放送日時の新しい順は、API側の並びをそのまま使う。 */
export function sortRecordings(recordings: Recording[], order: SortOrder): Recording[] {
  if (order === 'new') return recordings
  const byDate = (a: Recording, b: Recording) =>
    (a.broadcastAt ?? '').localeCompare(b.broadcastAt ?? '')
  return recordings.toSorted((a, b) => {
    if (order === 'old') return byDate(a, b)
    if (order === 'long') return b.duration - a.duration
    return a.program.localeCompare(b.program, 'ja') || byDate(b, a)
  })
}

/** 選択肢ごとの件数を数える。 */
export function countOptions(
  recordings: Recording[],
  pick: (recording: Recording) => { value: string; label: string }[],
): Option[] {
  const options = new Map<string, Option>()
  for (const recording of recordings) {
    // 1つの録音が同じ選択肢に2回数えられないよう、先に重複を除く
    const picked = new Map(pick(recording).map((item) => [item.value, item]))
    for (const { value, label } of picked.values()) {
      const option = options.get(value) ?? { value, label, count: 0 }
      option.count += 1
      options.set(value, option)
    }
  }
  return [...options.values()].sort((a, b) => a.label.localeCompare(b.label, 'ja'))
}
