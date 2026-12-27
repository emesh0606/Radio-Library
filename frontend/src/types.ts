/** APIとやり取りするデータの型。 */

export type PlayStatus = 'unheard' | 'partial' | 'heard'
export type ViewName = 'library' | 'continue' | 'people' | 'maintenance' | 'settings'

export interface Performer {
  id: number
  name: string
  raws: string[]
  /** 手動で追加した人ならtrue。録音のタグにある人はfalse。 */
  isGuest: boolean
}

export interface Recording {
  id: number
  station: string
  program: string
  programKey: string
  broadcastAt: string | null
  dateLabel: string
  lateNightLabel: string
  months: string[]
  duration: number
  isTimefree: boolean
  performers: Performer[]
  status: PlayStatus
  position: number
  playedAt: string | null
}

export interface Person {
  id: number
  name: string
  hidden: boolean
  aliases: { raw: string; count: number }[]
}

/** 出演者欄の一部分と、今の分け方。 */
export interface Credit {
  text: string
  names: string[]
  /** 手で直してあるか。 */
  corrected: boolean
  /** 1人か複数人かを、推測で決めているか。 */
  ambiguous: boolean
  count: number
}

export interface ScanResult {
  total: number
  added: number
  updated: number
  moved: number
  unchanged: number
  errors: number
  missing: number
  unreadable_folders: string[]
}

export interface ScanStatus {
  running: boolean
  done: number
  total: number
  result: ScanResult | null
  error: string
  revision: number
}

export interface DuplicateFile {
  id: number
  path: string
  station: string
  program: string
  program_key: string
  broadcastAt: string
  dateLabel: string
  duration: number
  size: number
}

export interface ProblemFile {
  id: number
  path: string
  error_reason: string
}

export interface Problems {
  duplicates: DuplicateFile[]
  errors: ProblemFile[]
  missing: ProblemFile[]
}
