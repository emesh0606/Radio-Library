<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import CreditTable from '../components/CreditTable.vue'
import { clearFilters, filterBy, loadLibrary } from '../composables/useLibrary'
import { runWithNotice } from '../composables/useNotice'
import { toKey } from '../format'
import type { Person } from '../types'

const emit = defineEmits<{ show: [] }>()

const tab = ref<'people' | 'credits'>('people')
const people = ref<Person[]>([])
const keyword = ref('')
const checked = ref<number[]>([])

const visible = computed(() => {
  const word = toKey(keyword.value)
  return people.value.filter((p) =>
    [p.name, ...p.aliases.map((a) => a.raw)].some((text) => toKey(text).includes(word)),
  )
})
// 検索語を変えながら選べるよう、選んだ人は一覧から消えてもここに残す
const selected = computed(() =>
  checked.value.flatMap((id) => people.value.find((p) => p.id === id) ?? []),
)

async function load(): Promise<void> {
  const data = await api.get<{ people: Person[] }>('/people')
  people.value = data.people
}

/** 変更を保存し、この画面とライブラリの両方を最新にする。 */
async function save(action: () => Promise<unknown>): Promise<void> {
  await runWithNotice(async () => {
    await action()
    await Promise.all([load(), loadLibrary()])
  })
}

async function merge(targetId: number): Promise<void> {
  const sourceIds = checked.value.filter((id) => id !== targetId)
  await save(() => api.post('/people/merge', { targetId, sourceIds }))
  checked.value = []
}

function update(person: Person, changes: Partial<Pick<Person, 'name' | 'hidden'>>): Promise<void> {
  const { name, hidden } = { ...person, ...changes }
  return save(() => api.put(`/people/${person.id}`, { name, hidden }))
}

/** 区切り方を直すと人物も増減するため、戻ってきたときに読み直す。 */
function showPeople(): void {
  tab.value = 'people'
  void runWithNotice(load)
}

/** 名前がくっついている人物から、その表記の手直しへ移る。 */
function showCredits(raw: string): void {
  tab.value = 'credits'
  keyword.value = raw
}

function showRecordings(person: Person): void {
  clearFilters()
  filterBy('person', String(person.id))
  emit('show')
}

onMounted(() => runWithNotice(load))
</script>

<template>
  <h2>出演者の名寄せ</h2>
  <div class="tabs">
    <button :class="{ primary: tab === 'people' }" :aria-pressed="tab === 'people'" @click="showPeople">
      人物
    </button>
    <button :class="{ primary: tab === 'credits' }" :aria-pressed="tab === 'credits'" @click="tab = 'credits'">
      区切り方
    </button>
  </div>
  <section class="card">
    <p v-if="tab === 'credits'" class="help">
      1人か複数人かを推測で分けた表記です。違っていたら、名前を「、」で区切って直してください。
      同じ表記なら、今後の録音にも反映します。ここにない表記は、名前で探すと出てきます。
    </p>
    <p v-else class="help">
      空白や全角・半角、カッコの違いは自動でまとめています。愛称や旧字体などは、同じ人を選んでまとめてください。
      「声優」のような出演者ではない語は、「タグに出す」のチェックを外すと表示されなくなります。
    </p>
    <input v-model="keyword" type="search" placeholder="名前で探す" aria-label="名前で探す" />
    <div v-if="tab === 'people' && selected.length" class="merge">
      <template v-if="selected.length === 1">「{{ selected[0]?.name }}」と同じ人を、続けて選んでください。</template>
      <template v-else>
        残す名前を選ぶとまとまります:
        <button v-for="p in selected" :key="p.id" @click="merge(p.id)">{{ p.name }}</button>
      </template>
      <button class="link" @click="checked = []">選択をやめる</button>
    </div>
  </section>

  <CreditTable v-if="tab === 'credits'" :keyword="keyword" />
  <table v-else class="table people">
    <thead>
      <tr><th></th><th>表示名</th><th>録音内の表記</th><th>タグに出す</th><th></th></tr>
    </thead>
    <tbody>
      <tr v-for="p in visible" :key="p.id">
        <td><input v-model="checked" type="checkbox" :value="p.id" :aria-label="`${p.name}を選択`" /></td>
        <td>
          <input
            :value="p.name"
            aria-label="表示名"
            @change="update(p, { name: ($event.target as HTMLInputElement).value })"
          />
        </td>
        <td>
          <div v-for="a in p.aliases" :key="a.raw" class="alias">
            {{ a.raw }}（{{ a.count }}）
            <button
              v-if="p.aliases.length > 1"
              class="link"
              title="同姓同名の別人だったときに使います"
              @click="save(() => api.post('/people/split', { raw: a.raw }))"
            >
              別人として分ける
            </button>
            <button class="link" title="複数人がくっついているときなどに使います" @click="showCredits(a.raw)">
              区切りを直す
            </button>
          </div>
        </td>
        <td>
          <input
            type="checkbox"
            :checked="!p.hidden"
            :aria-label="`${p.name}をタグに出す`"
            @change="update(p, { hidden: !p.hidden })"
          />
        </td>
        <td><button :disabled="p.hidden" @click="showRecordings(p)">録音を見る</button></td>
      </tr>
    </tbody>
  </table>
</template>

<style lang="scss" scoped>
@use '../styles/variables' as *;

.tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.merge {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 12px;
}

.people {
  margin: 16px 0;

  th:first-child {
    width: 36px;
  }
}

.alias .link {
  margin-left: 6px;
}

.alias {
  white-space: pre-wrap;
}
</style>
