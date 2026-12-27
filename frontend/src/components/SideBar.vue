<script setup lang="ts">
import { computed } from 'vue'
import { scanStatus, startScan } from '../composables/useScan'
import type { ViewName } from '../types'

const view = defineModel<ViewName>({ required: true })

const MENU: { name: ViewName; label: string }[] = [
  { name: 'library', label: 'ライブラリ' },
  { name: 'continue', label: '続きから聴く' },
  { name: 'people', label: '出演者の名寄せ' },
  { name: 'maintenance', label: 'メンテナンス' },
  { name: 'settings', label: '設定' },
]

const scanMessage = computed(() => {
  const status = scanStatus.value
  if (!status) return ''
  if (status.running) return `スキャン中 ${status.done} / ${status.total}`
  if (status.error) return '前回: 失敗しました'
  const result = status.result
  if (!result) return ''
  const changes = [
    result.added && `追加 ${result.added}`,
    result.updated && `更新 ${result.updated}`,
    result.moved && `移動 ${result.moved}`,
    result.missing && `不明 ${result.missing}`,
    result.errors && `エラー ${result.errors}`,
    result.unreadable_folders.length && '読めないフォルダあり',
  ].filter(Boolean)
  return `前回: ${changes.join('・') || '変更なし'}（${result.total} 件）`
})
</script>

<template>
  <nav class="sidebar">
    <h1 class="sidebar__title">らじらい</h1>
    <button v-for="item in MENU" :key="item.name" class="sidebar__item"
      :class="{ 'sidebar__item--active': view === item.name }" :aria-current="view === item.name ? 'page' : undefined"
      @click="view = item.name">
      {{ item.label }}
    </button>
    <div class="sidebar__scan">
      <p>{{ scanMessage }}</p>
      <button class="sidebar__scan-button" :disabled="scanStatus?.running" @click="startScan()">
        再スキャン
      </button>
    </div>
  </nav>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.sidebar {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 20px 10px 14px;
  overflow-y: auto;
  background: $color-sidebar;
  color: $color-sidebar-text;

  &__title {
    margin: 0 8px 18px;
    color: #fff;
    font-size: 17px;
  }

  &__item {
    padding: 10px 12px;
    border: 0;
    border-radius: $radius;
    background: transparent;
    color: inherit;
    text-align: left;

    &:hover {
      background: $color-sidebar-active;
    }

    &--active {
      background: $color-sidebar-active;
      color: #fff;
      font-weight: 700;
    }
  }

  &__scan {
    margin-top: auto;
    padding-top: 12px;
    border-top: 1px solid $color-sidebar-active;
    font-size: 12px;

    p {
      min-height: 1.5em;
      margin: 0 0 8px;
    }
  }

  &__scan-button {
    width: 100%;
    border-color: #64748b;
    background: transparent;
    color: #fff;
  }
}
</style>
