<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import { loadLibrary } from '../composables/useLibrary'
import { runWithNotice } from '../composables/useNotice'
import { toKey } from '../format'
import type { Credit } from '../types'

const props = defineProps<{ keyword: string }>()

const credits = ref<Credit[]>([])

// 全部を並べると多すぎるため、普段は推測で分けたものと手直ししたものだけを出す
const visible = computed(() => {
  const word = toKey(props.keyword)
  if (!word) return credits.value.filter((c) => c.ambiguous || c.corrected)
  return credits.value.filter((c) => [c.text, ...c.names].some((text) => toKey(text).includes(word)))
})

async function load(): Promise<void> {
  credits.value = (await api.get<{ credits: Credit[] }>('/credits')).credits
}

/** 失敗したときも読み直し、入力欄を保存されている内容に戻す。 */
async function save(action: () => Promise<unknown>): Promise<void> {
  await runWithNotice(action)
  await runWithNotice(() => Promise.all([load(), loadLibrary()]))
}

function correct(credit: Credit, input: HTMLInputElement): void {
  const names = input.value
  // 保存に失敗して値が変わらないと、Vueは入力欄を描き直さないため、先に戻しておく
  input.value = credit.names.join('、')
  void save(() => api.put('/credits', { text: credit.text, names }))
}

onMounted(() => runWithNotice(load))
</script>

<template>
  <p v-if="visible.length === 0" class="card empty">当てはまる表記はありません。</p>
  <table v-else class="table credits">
    <thead>
      <tr><th>元の表記</th><th>分け方（「、」で区切る）</th><th class="col-count">録音</th><th class="col-state"></th></tr>
    </thead>
    <tbody>
      <tr v-for="c in visible" :key="c.text">
        <td class="text">{{ c.text }}</td>
        <td>
          <input
            :value="c.names.join('、')"
            :aria-label="`${c.text}の分け方`"
            @change="correct(c, $event.target as HTMLInputElement)"
          />
          <span class="tags">
            <span v-for="name in c.names" :key="name" class="tag">{{ name }}</span>
          </span>
        </td>
        <td>{{ c.count }}件</td>
        <td>
          <template v-if="c.corrected">
            手直し済み
            <button class="link" @click="save(() => api.post('/credits/reset', { text: c.text }))">
              自動に戻す
            </button>
          </template>
        </td>
      </tr>
    </tbody>
  </table>
</template>

<style lang="scss" scoped>
.empty {
  margin-top: 16px;
}

.credits {
  margin: 16px 0;
  table-layout: fixed;
}

.col-count { width: 70px; }
.col-state { width: 110px; }

.text {
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 5px;
}
</style>
