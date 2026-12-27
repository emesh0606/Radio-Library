<script setup lang="ts">
import { computed } from 'vue'
import { recordings } from '../composables/useLibrary'
import { current, isPlaying, togglePlay } from '../composables/usePlayer'
import { formatTime } from '../format'
import type { Recording } from '../types'

const NEW_LIMIT = 20

const sections = computed(() => [
  {
    title: '途中の番組',
    empty: '途中まで聴いた番組はありません。',
    items: recordings.value
      .filter((r) => r.status === 'partial')
      .toSorted((a, b) => Date.parse(b.playedAt ?? '') - Date.parse(a.playedAt ?? '')),
  },
  {
    title: `新着の未聴（${NEW_LIMIT}件まで）`,
    empty: '未聴の番組はありません。',
    items: recordings.value.filter((r) => r.status === 'unheard').slice(0, NEW_LIMIT),
  },
])

function noteOf(recording: Recording): string {
  return recording.status === 'partial'
    ? `残り ${formatTime(recording.duration - recording.position)}`
    : formatTime(recording.duration)
}
</script>

<template>
  <h2>続きから聴く</h2>
  <section v-for="section in sections" :key="section.title" class="card section">
    <h3>{{ section.title }}</h3>
    <p v-if="section.items.length === 0">{{ section.empty }}</p>
    <ul>
      <li v-for="r in section.items" :key="r.id">
        <button @click="togglePlay(r.id)">
          {{ current?.id === r.id && isPlaying ? '❚❚ 停止' : '▶ 再生' }}
        </button>
        <div class="section__name">
          {{ r.program }}
          <small>{{ r.station }}　{{ r.dateLabel }}</small>
        </div>
        <span>{{ noteOf(r) }}</span>
      </li>
    </ul>
  </section>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.section {
  margin-bottom: 16px;

  li {
    display: flex;
    gap: 14px;
    align-items: center;
    padding: 8px 0;
    border-top: 1px solid $color-border;
  }

  &__name {
    flex: 1;
    min-width: 0;
  }

  small {
    display: block;
    color: $color-muted;
  }
}
</style>
