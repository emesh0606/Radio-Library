<script setup lang="ts">
import {
  changeSpeed,
  changeVolume,
  current,
  currentTime,
  duration,
  isMuted,
  isPlaying,
  saveVolume,
  seek,
  skip,
  SKIP_SECONDS,
  speed,
  SPEEDS,
  stop,
  toggleCurrent,
  toggleMute,
  volume,
} from '../composables/usePlayer'
import { formatTime } from '../format'
import PlayerIcon from './PlayerIcon.vue'
</script>

<template>
  <section v-if="current" class="player" aria-label="プレイヤー">
    <div class="player__info">
      <strong>{{ current.program }}</strong>
      <span>{{ current.station }}　{{ current.dateLabel }}</span>
    </div>
    <div class="player__buttons">
      <button class="round" aria-label="停止" title="停止（続きの位置は残ります）" @click="stop">
        <PlayerIcon name="stop" />
      </button>
      <button
        class="round"
        :aria-label="`${SKIP_SECONDS}秒戻す`"
        :title="`${SKIP_SECONDS}秒戻す（←キー）`"
        @click="skip(-SKIP_SECONDS)"
      >
        <PlayerIcon name="back" />
      </button>
      <button
        class="round round--play"
        :aria-label="isPlaying ? '一時停止' : '再生'"
        :title="`${isPlaying ? '一時停止' : '再生'}（スペースキー）`"
        @click="toggleCurrent"
      >
        <PlayerIcon :name="isPlaying ? 'pause' : 'play'" />
      </button>
      <button
        class="round"
        :aria-label="`${SKIP_SECONDS}秒送る`"
        :title="`${SKIP_SECONDS}秒送る（→キー）`"
        @click="skip(SKIP_SECONDS)"
      >
        <PlayerIcon name="forward" />
      </button>
    </div>
    <div class="player__seek">
      <span>{{ formatTime(currentTime) }}</span>
      <input
        type="range"
        min="0"
        :max="duration"
        step="1"
        :value="currentTime"
        aria-label="再生位置"
        @input="seek(Number(($event.target as HTMLInputElement).value))"
      />
      <span>{{ formatTime(duration) }}</span>
    </div>
    <div class="player__volume">
      <button
        class="round"
        :aria-label="isMuted ? '消音を解除' : '消音'"
        :title="isMuted ? '消音を解除' : '消音'"
        @click="toggleMute"
      >
        <PlayerIcon :name="isMuted || volume === 0 ? 'mute' : 'volume'" />
      </button>
      <input
        type="range"
        min="0"
        max="1"
        step="0.05"
        :value="isMuted ? 0 : volume"
        aria-label="音量"
        @input="changeVolume(Number(($event.target as HTMLInputElement).value))"
        @change="saveVolume"
      />
    </div>
    <label class="player__speed">
      速度
      <select
        :value="speed"
        title="番組ごとに記憶します"
        @change="changeSpeed(Number(($event.target as HTMLSelectElement).value))"
      >
        <option v-for="value in SPEEDS" :key="value" :value="value">{{ value }}倍</option>
      </select>
    </label>
  </section>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.player {
  display: grid;
  grid-template-columns: minmax(120px, 1fr) auto minmax(180px, 1.6fr) auto auto;
  gap: 16px;
  align-items: center;
  padding: 12px 20px;
  border-top: 1px solid $color-border;
  background: $color-surface;

  &__info {
    display: grid;
    min-width: 0;

    strong,
    span {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    span {
      color: $color-muted;
      font-size: 12px;
    }
  }

  &__buttons {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  &__seek {
    display: flex;
    gap: 10px;
    align-items: center;
    font-variant-numeric: tabular-nums;

    input {
      flex: 1;
      min-width: 0;
      accent-color: $color-accent;
    }
  }

  &__volume {
    display: flex;
    gap: 6px;
    align-items: center;

    input {
      width: 80px;
      accent-color: $color-accent;
    }
  }

  &__speed {
    display: flex;
    gap: 6px;
    align-items: center;
    color: $color-muted;
    font-size: 12px;
    white-space: nowrap;
  }
}

.round {
  display: grid;
  flex: none;
  place-items: center;
  width: 38px;
  height: 38px;
  padding: 0;
  border-radius: 50%;

  &--play {
    width: 46px;
    height: 46px;
    border-color: $color-sidebar;
    background: $color-sidebar;
    color: #fff;

    &:hover:not(:disabled) {
      background: $color-sidebar-active;
    }
  }
}
</style>
