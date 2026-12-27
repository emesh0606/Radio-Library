<script setup lang="ts">
import { onMounted, ref, useTemplateRef } from 'vue'
import { api } from '../api'
import { loadLibrary, personNames } from '../composables/useLibrary'
import { runWithNotice } from '../composables/useNotice'
import type { Recording } from '../types'

const props = defineProps<{ recording: Recording }>()
const emit = defineEmits<{ close: [] }>()

const name = ref('')
const nameInput = useTemplateRef('nameInput')

/** 保存後に一覧を読み直し、絞り込みの選択肢にもすぐ反映する。 */
async function add(): Promise<void> {
  const isSaved = await runWithNotice(async () => {
    await api.post(`/recordings/${props.recording.id}/guests`, { name: name.value })
    await loadLibrary()
  })
  if (isSaved) name.value = ''
  nameInput.value?.focus()
}

/** 日本語変換の取り消しにもEscを使うため、変換中は閉じない。 */
function closeByKey(event: KeyboardEvent): void {
  if (!event.isComposing) emit('close')
}

onMounted(() => nameInput.value?.focus())
</script>

<template>
  <form class="editor" @submit.prevent="add" @keydown.esc="closeByKey">
    <input
      ref="nameInput"
      v-model="name"
      list="person-names"
      placeholder="名前"
      aria-label="追加する出演者の名前"
    />
    <datalist id="person-names">
      <option v-for="value in personNames" :key="value" :value="value" />
    </datalist>
    <button :disabled="!name.trim()">追加</button>
    <button type="button" @click="emit('close')">閉じる</button>
  </form>
</template>

<style lang="scss" scoped>
.editor {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
  margin-top: 6px;

  input {
    width: 220px;
  }
}
</style>
