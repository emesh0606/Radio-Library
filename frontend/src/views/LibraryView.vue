<script setup lang="ts">
import FilterPanel from '../components/FilterPanel.vue'
import RecordingTable from '../components/RecordingTable.vue'
import { filtered } from '../composables/useLibrary'
</script>

<template>
  <h2>ライブラリ</h2>
  <FilterPanel />
  <RecordingTable :items="filtered" />
</template>
