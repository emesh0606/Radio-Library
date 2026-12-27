<script setup lang="ts">
/** プレイヤーの絵柄。文字の記号はフォントで大きさが変わるため、図形で描く。 */
const PATHS = {
  play: 'M8 5v14l11-7z',
  pause: 'M7 5h4v14H7zM13 5h4v14h-4z',
  stop: 'M6 6h12v12H6z',
  back: 'M12 5V1L6 6l6 5V7a6 6 0 1 1-6 6H4a8 8 0 1 0 8-8z',
  forward: 'M12 5V1l6 5-6 5V7a6 6 0 1 0 6 6h2a8 8 0 1 1-8-8z',
  volume: 'M3 9v6h4l5 5V4L7 9zM15 8v8a4.5 4.5 0 0 0 0-8z',
  mute: 'M3 9v6h4l5 5V4L7 9zM21 9.4 19.6 8 17.5 10.1 15.4 8 14 9.4l2.1 2.1L14 13.6l1.4 1.4 2.1-2.1 2.1 2.1 1.4-1.4-2.1-2.1z',
}
defineProps<{ name: keyof typeof PATHS }>()
</script>

<template>
  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">
    <path :d="PATHS[name]" />
  </svg>
</template>
