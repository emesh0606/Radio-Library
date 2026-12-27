<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { runWithNotice, showNotice } from '../composables/useNotice'
import { scanStatus, startScan } from '../composables/useScan'

/** pywebviewが画面に用意する、フォルダ選択の機能。 */
interface PywebviewWindow extends Window {
  pywebview?: { api: { pick_folder(): Promise<string | null> } }
}

const roots = ref<string[]>([])
const typedPath = ref('')

async function save(nextRoots: string[]): Promise<void> {
  const isSaved = await runWithNotice(async () => {
    roots.value = (await api.put<{ roots: string[] }>('/settings', { roots: nextRoots })).roots
  })
  if (!isSaved) return
  typedPath.value = ''
  if (roots.value.length) await startScan()
}

async function pickFolder(): Promise<void> {
  const bridge = (window as PywebviewWindow).pywebview
  if (!bridge) {
    showNotice('フォルダ選択は、アプリの画面でだけ使えます。パスを貼り付けてください。', true)
    return
  }
  const folder = await bridge.api.pick_folder()
  if (folder) await save([...roots.value, folder])
}

onMounted(() =>
  runWithNotice(async () => {
    roots.value = (await api.get<{ roots: string[] }>('/settings')).roots
  }),
)
</script>

<template>
  <h2>設定</h2>
  <section class="card">
    <h3>録音フォルダ</h3>
    <p class="help">
      らじれこの保存先を選んでください。放送局ごとのフォルダも、まとめて読み込みます。録音ファイルは変更しません。
    </p>
    <div v-for="root in roots" :key="root" class="row">
      <span>{{ root }}</span>
      <button @click="save(roots.filter((r) => r !== root))">対象から外す</button>
    </div>
    <button class="primary" @click="pickFolder">フォルダを選ぶ</button>
    <form class="row" @submit.prevent="save([...roots, typedPath.trim()])">
      <input v-model="typedPath" placeholder="または、パスを貼り付け" aria-label="フォルダのパス" />
      <button :disabled="!typedPath.trim()">追加</button>
    </form>
  </section>
  <section class="card reread">
    <h3>全件を読み直す</h3>
    <p class="help">
      番組名や出演者がおかしいときに、変更のないファイルも含めて読み直します。再生位置・視聴状態・名寄せ・追加した出演者は残ります。
    </p>
    <button :disabled="!roots.length || scanStatus?.running" @click="startScan(true)">全件を読み直す</button>
  </section>
</template>

<style lang="scss" scoped>
.reread {
  margin-top: 16px;
}

.row {
  display: flex;
  gap: 10px;
  align-items: center;
  margin: 12px 0;

  span,
  input {
    flex: 1;
    overflow-wrap: anywhere;
  }
}
</style>
