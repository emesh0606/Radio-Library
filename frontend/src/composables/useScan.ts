/** スキャンの進み具合を見守り、終わったら一覧を読み直す。 */

import { ref } from 'vue'
import { api } from '../api'
import type { ScanStatus } from '../types'
import { loadLibrary } from './useLibrary'
import { runWithNotice } from './useNotice'

export const scanStatus = ref<ScanStatus | null>(null)
let _isWatching = false

/** rereadをtrueにすると、変更のないファイルも読み直す。 */
export async function startScan(reread = false): Promise<void> {
  if (await runWithNotice(() => api.post('/scan', { reread }))) await watchScan()
}

/** スキャンが終わるまで、0.5秒ごとに状態を確認する。 */
export async function watchScan(): Promise<void> {
  if (_isWatching) return
  _isWatching = true
  await runWithNotice(async () => {
    do {
      scanStatus.value = await api.get<ScanStatus>('/scan')
      if (scanStatus.value.running) await new Promise((resolve) => setTimeout(resolve, 500))
    } while (scanStatus.value.running)
    if (scanStatus.value.error) throw new Error(`スキャンに失敗しました: ${scanStatus.value.error}`)
    await loadLibrary()
  })
  _isWatching = false
}
