<script setup lang="ts">
import { onMounted, onUnmounted, useTemplateRef } from 'vue'
import { clearFilters, filters, options, sortOrder } from '../composables/useLibrary'

const keywordInput = useTemplateRef('keywordInput')

const SELECTS = [
  { name: 'station', label: '放送局' },
  { name: 'program', label: '番組' },
  { name: 'person', label: '出演者' },
  { name: 'year', label: '放送年' },
  { name: 'month', label: '放送月' },
] as const

/** Ctrl+Fで、画面内のどこからでも検索欄へ移れるようにする。 */
function onKeydown(event: KeyboardEvent): void {
  if (event.ctrlKey && event.key.toLowerCase() === 'f') {
    event.preventDefault()
    keywordInput.value?.select()
  }
}

onMounted(() => {
  keywordInput.value?.focus()
  window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <section class="card filters">
    <label class="filters__keyword">
      キーワード（番組名・出演者・放送局）
      <input
        ref="keywordInput"
        v-model="filters.keyword"
        type="search"
      />
    </label>
    <label v-for="item in SELECTS" :key="item.name">
      {{ item.label }}
      <select v-model="filters[item.name]" :class="{ 'is-active': filters[item.name] }">
        <option value="">すべて</option>
        <option v-for="o in options[item.name]" :key="o.value" :value="o.value">
          {{ o.label }}（{{ o.count }}）
        </option>
      </select>
    </label>
    <label>
      視聴状態
      <select v-model="filters.status" :class="{ 'is-active': filters.status }">
        <option value="">すべて</option>
        <option value="unheard">未聴</option>
        <option value="partial">途中</option>
        <option value="heard">聴取済み</option>
      </select>
    </label>
    <label>
      並べ替え
      <select v-model="sortOrder">
        <option value="new">放送日時が新しい順</option>
        <option value="old">放送日時が古い順</option>
        <option value="program">番組名順</option>
        <option value="long">録音が長い順</option>
      </select>
    </label>
    <button class="filters__clear" @click="clearFilters">条件を消す</button>
  </section>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.filters {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  align-items: end;

  label {
    display: grid;
    gap: 4px;
    color: $color-muted;
    font-size: 12px;
  }

  &__keyword {
    grid-column: 1 / -1;

    input {
      font-size: 16px;
    }
  }

  &__clear {
    justify-self: start;
  }

  // 絞り込みを消し忘れて「見つからない」と勘違いしないよう、使用中の条件を目立たせる
  .is-active {
    border-color: $color-accent;
    background: $color-accent-light;
  }
}
</style>
