<script setup lang="ts">
import type { useReviewNotes } from '../composables/useReviewNotes'

type NotesStore = ReturnType<typeof useReviewNotes>

const props = defineProps<{
  store: NotesStore
  depth: number
  idPrefix: string
}>()

const { note, noteStatus, gameNote, gameNoteStatus, notedDepths, scheduleMoveNoteSave, scheduleGameNoteSave } = props.store
</script>

<template>
  <div class="section-heading">
    <div><h3>复盘笔记</h3><p>内容自动保存在本机，无需手动提交</p></div>
    <span class="subtle-badge">{{ notedDepths.size }} 手已记</span>
  </div>
  <div class="note-section">
    <div class="note-heading"><label :for="`${idPrefix}-game-note`">本局总结</label><span role="status">{{ gameNoteStatus }}</span></div>
    <textarea :id="`${idPrefix}-game-note`" v-model="gameNote" rows="5" placeholder="记录本局策略、胜负原因和后续训练方向…" @input="scheduleGameNoteSave"></textarea>
  </div>
  <div class="note-section">
    <div class="note-heading"><label :for="`${idPrefix}-review-note`">当前手笔记</label><span role="status">{{ noteStatus }}</span></div>
    <textarea :id="`${idPrefix}-review-note`" v-model="note" rows="8" :placeholder="`记录第 ${depth} 手的想法、疑问或替代方案…`" @input="scheduleMoveNoteSave"></textarea>
  </div>
  <p class="local-note">笔记只存储在当前浏览器中，不会上传或写入棋谱。</p>
</template>
