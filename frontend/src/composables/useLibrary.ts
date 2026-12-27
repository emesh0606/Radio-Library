/** 録音一覧と絞り込み条件を、画面全体で共有する。 */

import { computed, reactive, ref } from 'vue'
import { api } from '../api'
import {
  applyFilters,
  countOptions,
  EMPTY_FILTERS,
  searchTextOf,
  sortRecordings,
  type Filters,
  type SortOrder,
} from '../filter'
import type { PlayStatus, Recording } from '../types'

export const recordings = ref<Recording[]>([])
export const speeds = ref<Record<string, number>>({})
export const filters = reactive<Filters>({ ...EMPTY_FILTERS })
export const sortOrder = ref<SortOrder>('new')

const _searchTexts = computed(() => new Map(recordings.value.map((r) => [r.id, searchTextOf(r)])))

export const filtered = computed(() =>
  sortRecordings(applyFilters(recordings.value, _searchTexts.value, filters), sortOrder.value),
)

/** 自分以外の条件で絞った録音。選ぶと0件になる選択肢を出さないために使う。 */
function _without(...names: (keyof Filters)[]): Recording[] {
  const others = { ...filters }
  for (const name of names) others[name] = ''
  return applyFilters(recordings.value, _searchTexts.value, others)
}

export const options = computed(() => ({
  station: countOptions(_without('station'), (r) => [{ value: r.station, label: r.station }]),
  program: countOptions(_without('program'), (r) => [{ value: r.programKey, label: r.program }]),
  person: countOptions(_without('person'), (r) =>
    r.performers.map((p) => ({ value: String(p.id), label: p.name })),
  ),
  year: countOptions(_without('year'), (r) =>
    r.months
      .filter((m) => !filters.month || m.endsWith(`-${filters.month}`))
      .map((m) => ({ value: m.slice(0, 4), label: `${m.slice(0, 4)}年` })),
  ).reverse(),
  month: countOptions(_without('month'), (r) =>
    r.months
      .filter((m) => !filters.year || m.startsWith(filters.year))
      .map((m) => ({ value: m.slice(5), label: `${Number(m.slice(5))}月` })),
  ).sort((a, b) => a.value.localeCompare(b.value)),
}))

/** 入力候補に出す、登録済みの出演者名。 */
export const personNames = computed(() =>
  [
    ...new Set(recordings.value.flatMap((r) => r.performers.map((person) => person.name))),
  ].sort((a, b) => a.localeCompare(b, 'ja')),
)

export async function loadLibrary(): Promise<void> {
  const data = await api.get<{ recordings: Recording[]; speeds: Record<string, number> }>(
    '/recordings',
  )
  recordings.value = data.recordings
  speeds.value = data.speeds
}

/** 手動で追加したゲストを、その録音から外す。 */
export async function removeGuest(recordingId: number, personId: number): Promise<void> {
  await api.post(`/recordings/${recordingId}/guests/remove`, { personId })
  await loadLibrary()
}

export function clearFilters(): void {
  Object.assign(filters, EMPTY_FILTERS)
}

/** タグをクリックしたときの絞り込み。他の条件は残し、組み合わせられるようにする。 */
export function filterBy(name: keyof Filters, value: string): void {
  filters[name] = value
}

export async function changeStatus(ids: number[], status: PlayStatus): Promise<void> {
  await api.put('/recordings/status', { ids, status })
  const targets = new Set(ids)
  for (const recording of recordings.value) {
    if (targets.has(recording.id)) Object.assign(recording, { status, position: 0 })
  }
}
