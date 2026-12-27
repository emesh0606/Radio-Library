<script setup lang="ts">
import { onMounted, onUnmounted, ref, useTemplateRef } from 'vue'
import { api } from './api'
import BackToTop from './components/BackToTop.vue'
import PlayerBar from './components/PlayerBar.vue'
import SideBar from './components/SideBar.vue'
import { loadLibrary } from './composables/useLibrary'
import { notice, runWithNotice } from './composables/useNotice'
import { current, setInitialVolume, skip, SKIP_SECONDS, toggleCurrent } from './composables/usePlayer'
import { watchScan } from './composables/useScan'
import type { ViewName } from './types'
import ContinueView from './views/ContinueView.vue'
import LibraryView from './views/LibraryView.vue'
import MaintenanceView from './views/MaintenanceView.vue'
import PeopleView from './views/PeopleView.vue'
import SettingsView from './views/SettingsView.vue'

const view = ref<ViewName>('library')
const mainArea = useTemplateRef('mainArea')

/** どの画面でも使える、再生用のキー操作。 */
function onKeydown(event: KeyboardEvent): void {
  if (event.ctrlKey || event.altKey || event.metaKey || !current.value) return
  // 文字入力中の矢印キーや空白を、再生操作として横取りしない
  const target = event.target as HTMLElement
  if (target.closest('input, select, textarea')) return
  if (event.key === 'ArrowLeft') skip(-SKIP_SECONDS)
  else if (event.key === 'ArrowRight') skip(SKIP_SECONDS)
  // ボタン上の空白キーは「押す」操作なので、二重に反応させない
  else if (event.key === ' ' && !target.closest('button')) toggleCurrent()
  else return
  event.preventDefault()
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  await runWithNotice(async () => {
    await loadLibrary()
    const { roots, volume } = await api.get<{ roots: string[]; volume: number }>('/settings')
    setInitialVolume(volume)
    if (roots.length === 0) view.value = 'settings'
  })
  await watchScan()
})
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="layout">
    <SideBar v-model="view" />
    <main ref="mainArea" class="layout__main">
      <LibraryView v-if="view === 'library'" />
      <ContinueView v-else-if="view === 'continue'" />
      <PeopleView v-else-if="view === 'people'" @show="view = 'library'" />
      <MaintenanceView v-else-if="view === 'maintenance'" />
      <SettingsView v-else />
    </main>
    <BackToTop v-if="mainArea" :target="mainArea" class="layout__top" />
    <PlayerBar v-if="current" class="layout__player" />
    <p v-if="notice" class="notice" :class="{ 'notice--error': notice.isError }" role="status">
      {{ notice.text }}
    </p>
  </div>
</template>

<style lang="scss" scoped>
@use './styles/variables' as *;

.layout {
  display: grid;
  grid-template: 1fr auto / 200px 1fr;
  height: 100vh;

  &__main {
    grid-area: 1 / 2;
    overflow-y: auto;
    // 下の余白は、一番下までスクロールしたとき「上に戻る」が最後の行に重ならないため
    padding: 24px 24px 80px;
  }

  // 本文と同じ枠の右下に重ねる。枠はプレイヤーの分だけ縮むので、下に隠れない
  &__top {
    grid-area: 1 / 2;
    place-self: end;
    margin: 0 28px 20px 0;
  }

  &__player {
    grid-row: 2;
    grid-column: 1 / -1;
  }
}

.notice {
  position: fixed;
  bottom: 100px;
  left: 50%;
  z-index: 10;
  max-width: 80vw;
  margin: 0;
  padding: 10px 18px;
  border-radius: $radius;
  background: $color-sidebar;
  color: #fff;
  transform: translateX(-50%);

  &--error {
    background: $color-danger;
  }
}
</style>
