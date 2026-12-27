<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { changeStatus, filterBy, removeGuest } from '../composables/useLibrary'
import { runWithNotice } from '../composables/useNotice'
import { current, isPlaying, resetIfPaused, togglePlay } from '../composables/usePlayer'
import { formatTime, STATUS_LABELS } from '../format'
import type { PlayStatus, Recording } from '../types'
import GuestEditor from './GuestEditor.vue'

const props = defineProps<{ items: Recording[] }>()

// 件数が増えても入力のたびに重くならないよう、表示は少しずつ増やす
const PAGE_SIZE = 200
const limit = ref(PAGE_SIZE)
const checked = ref<number[]>([])
// 出演者を追加中の録音。入力欄が並んで見づらくならないよう、開くのは1件だけにする
const editingId = ref<number | null>(null)
const visible = computed(() => props.items.slice(0, limit.value))
const allChecked = computed({
  get: () => props.items.length > 0 && checked.value.length === props.items.length,
  set: (value) => (checked.value = value ? props.items.map((r) => r.id) : []),
})

// 絞り込みで見えなくなった録音を、気付かずに一括変更しないため選択から外す
watch(
  () => props.items.map((r) => r.id).join(),
  () => {
    const ids = new Set(props.items.map((r) => r.id))
    checked.value = checked.value.filter((id) => ids.has(id))
    limit.value = PAGE_SIZE
  },
)

async function setStatus(ids: number[], status: PlayStatus): Promise<void> {
  const isChanged = await runWithNotice(() => changeStatus(ids, status))
  if (isChanged) {
    resetIfPaused(ids)
    checked.value = []
  }
}

/** 状態の表示を押すと、聴取済みと未聴を切り替える。 */
function toggleStatus(recording: Recording): void {
  void setStatus([recording.id], recording.status === 'heard' ? 'unheard' : 'heard')
}

function progressOf(recording: Recording): string {
  return `${Math.round((recording.position / Math.max(1, recording.duration)) * 100)}%`
}
</script>

<template>
  <div class="toolbar">
    <span class="toolbar__count">{{ items.length }} 件</span>
    <template v-if="checked.length">
      <span>{{ checked.length }} 件を選択中</span>
      <button @click="setStatus(checked, 'heard')">聴取済みにする</button>
      <button @click="setStatus(checked, 'unheard')">未聴にする</button>
    </template>
    <span v-else class="toolbar__hint">局名・番組名・出演者をクリックすると絞り込みます</span>
  </div>
  <p v-if="items.length === 0" class="card empty">
    条件に合う録音がありません。「条件を消す」で全件に戻せます。
  </p>
  <table v-else class="table">
    <thead>
      <tr>
        <th class="col-check">
          <input v-model="allChecked" type="checkbox" aria-label="表示中の録音をすべて選択" />
        </th>
        <th class="col-play"></th>
        <th class="col-date">放送日時</th>
        <th>番組・出演者</th>
        <th class="col-time">長さ</th>
        <th class="col-status">状態</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in visible" :key="r.id" :class="{ 'is-current': current?.id === r.id }">
        <td><input v-model="checked" type="checkbox" :value="r.id" :aria-label="`${r.program}を選択`" /></td>
        <td>
          <button
            class="play"
            :aria-label="current?.id === r.id && isPlaying ? '一時停止' : `${r.program}を再生`"
            @click="togglePlay(r.id)"
          >
            {{ current?.id === r.id && isPlaying ? '❚❚' : '▶' }}
          </button>
        </td>
        <td class="date">
          {{ r.dateLabel }}
          <small v-if="r.lateNightLabel">{{ r.lateNightLabel }}</small>
        </td>
        <td>
          <button class="link program" @click="filterBy('program', r.programKey)">{{ r.program }}</button>
          <div class="tags">
            <button class="tag tag--station" @click="filterBy('station', r.station)">{{ r.station }}</button>
            <span v-for="p in r.performers" :key="p.id" class="guest">
                <button class="tag tag--person" @click="filterBy('person', String(p.id))">{{ p.name }}</button>
                <button
                  v-if="p.isGuest"
                  class="tag guest__remove"
                  :aria-label="`${p.name}のタグを消す`"
                  title="このタグを消す"
                  @click="runWithNotice(() => removeGuest(r.id, p.id))"
                >
                  ✕
                </button>
            </span>
            <button
              v-if="editingId !== r.id"
              class="tag tag--add"
              :aria-label="`${r.program}に出演者を追加`"
              @click="editingId = r.id"
            >
              ＋出演者
            </button>
          </div>
          <GuestEditor v-if="editingId === r.id" :recording="r" @close="editingId = null" />
        </td>
        <td class="time">{{ formatTime(r.duration) }}</td>
        <td>
          <button
            class="status"
            :class="`status--${r.status}`"
            :title="r.status === 'heard' ? '押すと未聴に戻します' : '押すと聴取済みにします'"
            @click="toggleStatus(r)"
          >
            {{ STATUS_LABELS[r.status] }}
          </button>
          <div v-if="r.position > 0" class="progress"><i :style="{ width: progressOf(r) }"></i></div>
        </td>
      </tr>
    </tbody>
  </table>
  <button v-if="items.length > limit" class="more" @click="limit += PAGE_SIZE">さらに表示</button>
</template>

<style lang="scss" scoped>
@use '../styles/recording-table';
</style>
