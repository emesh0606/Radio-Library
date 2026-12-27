/** 画面下に短いメッセージを出す。 */

import { ref } from 'vue'

export const notice = ref<{ text: string; isError: boolean } | null>(null)
let _timer = 0

export function showNotice(text: string, isError = false): void {
  notice.value = { text, isError }
  window.clearTimeout(_timer)
  _timer = window.setTimeout(() => (notice.value = null), isError ? 8000 : 3000)
}

/** 失敗したときに理由を画面へ出す。成功したかどうかを返す。 */
export async function runWithNotice(action: () => Promise<unknown>): Promise<boolean> {
  try {
    await action()
    return true
  } catch (error) {
    showNotice(error instanceof Error ? error.message : String(error), true)
    return false
  }
}
