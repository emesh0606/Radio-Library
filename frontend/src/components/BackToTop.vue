<script setup lang="ts">
import { onMounted, onUnmounted, ref } from 'vue'

const props = defineProps<{ target: HTMLElement | null }>()

// 一番上からこの距離（px）以上スクロールしたら表示する
const SHOW_FROM = 128
const isVisible = ref(false)

function update(): void {
  isVisible.value = (props.target?.scrollTop ?? 0) >= SHOW_FROM
}

function scrollToTop(): void {
  const isMotionReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  props.target?.scrollTo({ top: 0, behavior: isMotionReduced ? 'auto' : 'smooth' })
}

// スクロールするのはページ全体ではなく右側の領域なので、そこを直接見張る
onMounted(() => props.target?.addEventListener('scroll', update, { passive: true }))
onUnmounted(() => props.target?.removeEventListener('scroll', update))
</script>

<template>
  <button v-show="isVisible" class="back-to-top" aria-label="一番上に戻る" title="一番上に戻る" @click="scrollToTop">
    <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true">
      <path d="M12 20V5M5 12l7-7 7 7" />
    </svg>
  </button>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.back-to-top {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  padding: 0;
  border-color: $color-sidebar;
  border-radius: 50%;
  background: $color-sidebar;
  color: #fff;
  box-shadow: 0 2px 8px rgb(0 0 0 / 30%);

  &:hover:not(:disabled) {
    background: $color-sidebar-active;
  }
}
</style>
