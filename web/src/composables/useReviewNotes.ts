import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

export function useReviewNotes(
  gameKey: () => string,
  moveDepth: () => number,
  namespace = 'goreview',
) {
  const note = ref('')
  const noteStatus = ref('')
  const gameNote = ref('')
  const gameNoteStatus = ref('')
  const notedDepths = ref(new Set<number>())

  let loadedGameKey = ''
  let moveNoteTimer: ReturnType<typeof setTimeout> | null = null
  let gameNoteTimer: ReturnType<typeof setTimeout> | null = null
  let pendingMoveNote: { key: string; value: string } | null = null
  let pendingGameNote: { key: string; value: string } | null = null

  function noteKey() {
    return `${namespace}.note.${gameKey() || 'unknown'}.${moveDepth()}`
  }

  function gameNoteKey() {
    return `${namespace}.summary.${gameKey() || 'unknown'}`
  }

  function readStoredValue(key: string) {
    try {
      return localStorage.getItem(key) || ''
    } catch {
      return ''
    }
  }

  function writeStoredValue(key: string, value: string) {
    try {
      if (value.trim()) localStorage.setItem(key, value)
      else localStorage.removeItem(key)
      return true
    } catch {
      return false
    }
  }

  function refreshNotedDepths() {
    const next = new Set<number>()
    const prefix = `${namespace}.note.${gameKey() || 'unknown'}.`
    try {
      for (let index = 0; index < localStorage.length; index += 1) {
        const key = localStorage.key(index)
        if (!key?.startsWith(prefix)) continue
        const value = localStorage.getItem(key)
        const depth = Number(key.slice(prefix.length))
        if (value?.trim() && Number.isInteger(depth)) next.add(depth)
      }
    } catch {}
    notedDepths.value = next
  }

  function loadNote() {
    note.value = readStoredValue(noteKey())
    noteStatus.value = ''
  }

  function commitMoveNote(key: string, value: string) {
    if (!writeStoredValue(key, value)) {
      if (key === noteKey()) noteStatus.value = '保存失败，请检查浏览器存储'
      return
    }
    const prefix = `${namespace}.note.${gameKey() || 'unknown'}.`
    if (key.startsWith(prefix)) {
      const depth = Number(key.slice(prefix.length))
      if (value.trim() && Number.isInteger(depth)) notedDepths.value.add(depth)
      else notedDepths.value.delete(depth)
    }
    if (key === noteKey()) noteStatus.value = '已自动保存'
  }

  function flushMoveNote() {
    if (moveNoteTimer) clearTimeout(moveNoteTimer)
    moveNoteTimer = null
    if (!pendingMoveNote) return
    const pending = pendingMoveNote
    pendingMoveNote = null
    commitMoveNote(pending.key, pending.value)
  }

  function scheduleMoveNoteSave() {
    pendingMoveNote = { key: noteKey(), value: note.value }
    noteStatus.value = '正在自动保存…'
    if (moveNoteTimer) clearTimeout(moveNoteTimer)
    moveNoteTimer = setTimeout(flushMoveNote, 500)
  }

  function flushGameNote() {
    if (gameNoteTimer) clearTimeout(gameNoteTimer)
    gameNoteTimer = null
    if (!pendingGameNote) return
    const pending = pendingGameNote
    pendingGameNote = null
    gameNoteStatus.value = writeStoredValue(pending.key, pending.value)
      ? '已自动保存'
      : '保存失败，请检查浏览器存储'
  }

  function scheduleGameNoteSave() {
    pendingGameNote = { key: gameNoteKey(), value: gameNote.value }
    gameNoteStatus.value = '正在自动保存…'
    if (gameNoteTimer) clearTimeout(gameNoteTimer)
    gameNoteTimer = setTimeout(flushGameNote, 500)
  }

  watch([gameKey, moveDepth], () => {
    flushMoveNote()
    const currentGameKey = gameKey() || 'unknown'
    if (currentGameKey !== loadedGameKey) {
      flushGameNote()
      loadedGameKey = currentGameKey
      gameNote.value = readStoredValue(gameNoteKey())
      gameNoteStatus.value = gameNote.value ? '已从本机恢复' : ''
      refreshNotedDepths()
    }
    loadNote()
  }, { immediate: true })

  onMounted(() => window.addEventListener('pagehide', flushAllNotes))
  onBeforeUnmount(() => {
    window.removeEventListener('pagehide', flushAllNotes)
    flushAllNotes()
  })

  function flushAllNotes() {
    flushMoveNote()
    flushGameNote()
  }

  return {
    note,
    noteStatus,
    gameNote,
    gameNoteStatus,
    notedDepths,
    scheduleMoveNoteSave,
    scheduleGameNoteSave,
    flushAllNotes,
  }
}
