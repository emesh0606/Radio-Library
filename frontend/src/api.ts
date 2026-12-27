/** Python側のAPIを呼び出す。 */

async function _request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-Radio-Library': '1' },
    body: body === undefined ? undefined : JSON.stringify(body),
    // 画面を閉じる瞬間の再生位置の保存が、途中で打ち切られないようにする
    keepalive: method === 'PUT' && path.endsWith('/playback'),
  })
  const data = await response.json().catch(() => null)
  if (!response.ok) throw new Error(data?.error ?? `通信に失敗しました（${response.status}）`)
  return data as T
}

export const api = {
  get: <T>(path: string) => _request<T>('GET', path),
  post: <T>(path: string, body: unknown = {}) => _request<T>('POST', path, body),
  put: <T>(path: string, body: unknown) => _request<T>('PUT', path, body),
}
