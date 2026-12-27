<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import { runWithNotice } from '../composables/useNotice'
import { scanStatus } from '../composables/useScan'
import { formatTime } from '../format'
import type { DuplicateFile, Problems } from '../types'

const problems = ref<Problems | null>(null)

/** 同じ局・番組・放送日時のファイルを、1つの組にまとめる。 */
const duplicateSets = computed(() => {
  const sets = Map.groupBy(
    problems.value?.duplicates ?? [],
    (file: DuplicateFile) => `${file.station}\n${file.program_key}\n${file.broadcastAt}`,
  )
  return [...sets.values()]
})

function load(): Promise<boolean> {
  return runWithNotice(async () => (problems.value = await api.get<Problems>('/problems')))
}

function reveal(id: number): void {
  void runWithNotice(() => api.post(`/recordings/${id}/reveal`))
}

async function forget(ids: number[]): Promise<void> {
  await runWithNotice(() => api.post('/problems/missing/forget', { ids }))
  await load()
}

/** 件数が多いと元に戻せない影響も大きいので、まとめて消すときだけ確認する。 */
function forgetAll(): void {
  const ids = problems.value?.missing.map((file) => file.id) ?? []
  if (window.confirm(`${ids.length}件の登録と聴取履歴を消します。元に戻せません。`)) void forget(ids)
}

onMounted(load)
watch(() => scanStatus.value?.revision, load)
</script>

<template>
  <h2>メンテナンス</h2>
  <template v-if="problems">
    <section class="card block">
      <h3>重複候補（{{ duplicateSets.length }}組）</h3>
      <p class="help">
        局・番組・放送日時が同じファイルです。このアプリは録音ファイルを消しません。不要なものはフォルダで削除してください。
      </p>
      <div v-for="files in duplicateSets" :key="files[0]?.id" class="set">
        <strong>{{ files[0]?.program }}</strong>　{{ files[0]?.station }}　{{ files[0]?.dateLabel }}
        <div v-for="file in files" :key="file.id" class="file">
          <span>{{ file.path }}</span>
          <span class="file__size">{{ formatTime(file.duration) }}／{{ (file.size / 1048576).toFixed(1) }}MB</span>
          <button @click="reveal(file.id)">フォルダで表示</button>
        </div>
      </div>
    </section>
    <section class="card block">
      <h3>読み取れなかったファイル（{{ problems.errors.length }}件）</h3>
      <div v-for="file in problems.errors" :key="file.id" class="file">
        <span>{{ file.path }}<small>{{ file.error_reason }}</small></span>
        <button @click="reveal(file.id)">フォルダで表示</button>
      </div>
    </section>
    <section class="card block">
      <h3>見つからなくなったファイル（{{ problems.missing.length }}件）</h3>
      <p class="help">
        ファイルを戻して再スキャンすると、聴取履歴ごと一覧に復帰します。もう戻さないものは、ここから消せます。
      </p>
      <button v-if="problems.missing.length > 1" @click="forgetAll">すべて消す</button>
      <div v-for="file in problems.missing" :key="file.id" class="file">
        <span>{{ file.path }}</span>
        <button @click="forget([file.id])">消す</button>
      </div>
    </section>
  </template>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.block {
  margin-bottom: 16px;
}

.set {
  padding: 10px 0;
  border-top: 1px solid $color-border;
}

.file {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 4px 0;

  span:first-child {
    flex: 1;
    overflow-wrap: anywhere;
  }

  small {
    display: block;
    color: $color-danger;
  }

  &__size {
    white-space: nowrap;
  }
}
</style>
