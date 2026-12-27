/** 音声の再生と、再生位置の保存を行う。 */

import { computed, ref } from 'vue'
import { api } from '../api'
import type { PlayStatus } from '../types'
import { recordings, speeds } from './useLibrary'
import { runWithNotice, showNotice } from './useNotice'

export const SPEEDS = [0.75, 1, 1.25, 1.5, 1.75, 2]
export const SKIP_SECONDS = 10
const _SAVE_INTERVAL_MS = 5000

const _currentId = ref<number | null>(null)
// 一覧が読み直されても、最新の情報を表示するためにidから引く
export const current = computed(
  () => recordings.value.find((r) => r.id === _currentId.value) ?? null,
)
export const isPlaying = ref(false)
export const currentTime = ref(0)
export const duration = ref(0)
export const speed = ref(1)
export const volume = ref(1)
export const isMuted = ref(false)

// 画面を切り替えても再生が続くように、Vueの部品の外で1つだけ持つ
const _audio = new Audio()
_audio.preload = 'metadata'
let _lastSavedAt = 0
// 読み込みが終わる前の位置0を保存して、続きの位置を消さないための印
let _isReady = false

/** 再生中の番組なら一時停止・再開し、別の番組なら続きから再生する。 */
export async function togglePlay(id: number): Promise<void> {
  if (id === _currentId.value) {
    if (_audio.paused) await _play()
    else _audio.pause()
    return
  }
  const next = recordings.value.find((r) => r.id === id)
  if (!next) return
  savePosition()
  _isReady = false
  _currentId.value = id
  currentTime.value = next.position
  duration.value = next.duration
  speed.value = speeds.value[next.programKey] ?? 1
  _audio.src = `/api/recordings/${id}/audio`
  // srcを変えるとブラウザが速度を初期値へ戻すため、両方に設定する
  _audio.defaultPlaybackRate = speed.value
  _audio.playbackRate = speed.value
  await _play()
}

export function toggleCurrent(): void {
  if (_currentId.value !== null) void togglePlay(_currentId.value)
}

export function seek(seconds: number): void {
  if (!_isReady) return
  _audio.currentTime = Math.min(Math.max(0, seconds), duration.value)
  currentTime.value = _audio.currentTime
}

export function skip(seconds: number): void {
  seek(_audio.currentTime + seconds)
}

export async function changeSpeed(value: number): Promise<void> {
  speed.value = value
  _audio.defaultPlaybackRate = value
  _audio.playbackRate = value
  const programKey = current.value?.programKey
  if (!programKey) return
  speeds.value[programKey] = value
  await runWithNotice(() => api.put('/speeds', { programKey, speed: value }))
}

/** 再生をやめてプレイヤーを閉じる。位置は残すので、次は続きから始まる。 */
export function stop(): void {
  savePosition()
  _unload()
}

export function setInitialVolume(value: number): void {
  volume.value = value
  _audio.volume = value
}

/** 音量を変える。つまみを動かしている間は保存せず、離したときに保存する。 */
export function changeVolume(value: number): void {
  setInitialVolume(value)
  // 消音中につまみを動かしたのに、音が出ないままになるのを防ぐ
  isMuted.value = false
  _audio.muted = false
}

/** 音量はブラウザに覚えさせず、Python側に保存する。ポート番号が起動のたびに変わり、消えるため。 */
export function saveVolume(): void {
  void runWithNotice(() => api.put('/volume', { volume: volume.value }))
}

export function toggleMute(): void {
  isMuted.value = !isMuted.value
  _audio.muted = isMuted.value
}

export function savePosition(): void {
  const id = _currentId.value
  if (id === null || !_isReady) return
  _lastSavedAt = Date.now()
  void runWithNotice(async () => {
    const saved = await api.put<{ status: PlayStatus; position: number }>(
      `/recordings/${id}/playback`,
      { position: _audio.currentTime },
    )
    const target = recordings.value.find((r) => r.id === id)
    if (target) Object.assign(target, saved, { playedAt: new Date().toISOString() })
  })
}

/** 未聴・聴取済みを手動で変えた番組が停止中なら、プレイヤーの位置も先頭へ戻す。 */
export function resetIfPaused(ids: number[]): void {
  if (_currentId.value === null || !ids.includes(_currentId.value) || !_audio.paused) return
  _unload()
}

/** 音声を手放し、何も再生していない状態に戻す。 */
function _unload(): void {
  _isReady = false
  _currentId.value = null
  isPlaying.value = false
  _audio.pause()
  _audio.removeAttribute('src')
  _audio.load()
}

async function _play(): Promise<void> {
  try {
    await _audio.play()
  } catch (error) {
    // 素早く別の番組へ切り替えたときの中断は、失敗ではない
    if (error instanceof DOMException && error.name === 'AbortError') return
    showNotice('再生できませんでした。ファイルの場所と形式を確認してください。', true)
  }
}

_audio.addEventListener('loadedmetadata', () => {
  duration.value = _audio.duration
  const position = current.value?.position ?? 0
  if (position > 0) _audio.currentTime = position
  _isReady = true
})
_audio.addEventListener('timeupdate', () => {
  if (!_isReady) return
  currentTime.value = _audio.currentTime
  if (!_audio.paused && Date.now() - _lastSavedAt > _SAVE_INTERVAL_MS) savePosition()
})
_audio.addEventListener('play', () => (isPlaying.value = true))
_audio.addEventListener('pause', () => {
  isPlaying.value = false
  savePosition()
})
_audio.addEventListener('seeked', () => {
  if (_audio.paused) savePosition()
})
window.addEventListener('pagehide', savePosition)
