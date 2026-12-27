/** 表示用の変換をまとめる。 */

import type { PlayStatus } from './types'

export const STATUS_LABELS: Record<PlayStatus, string> = {
  unheard: '未聴',
  partial: '途中',
  heard: '聴取済み',
}

/** 秒数を「1:02:03」または「2:03」の形にする。 */
export function formatTime(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const rest = String(total % 60).padStart(2, '0')
  return hours > 0 ? `${hours}:${String(minutes).padStart(2, '0')}:${rest}` : `${minutes}:${rest}`
}

/** 空白・全角半角・大文字小文字の違いを無視した、比較用の文字列を作る。 */
export function toKey(text: string): string {
  return text.normalize('NFKC').replace(/\s+/g, '').toLowerCase()
}
