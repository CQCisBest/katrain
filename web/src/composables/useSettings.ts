import { reactive, watch } from 'vue'
import { boardThemes, type BoardThemeName } from '../utils/boardTheme'

export interface AppSettings {
  boardTheme: BoardThemeName
  mistakeThreshold: number
  syncKaTrain: boolean
}

const STORAGE_KEY = 'goreview.settings'
const DEFAULTS: AppSettings = { boardTheme: 'wood', mistakeThreshold: 5, syncKaTrain: true }

function isTheme(value: unknown): value is BoardThemeName {
  return typeof value === 'string' && value in boardThemes
}

function loadSettings(): AppSettings {
  const merged = { ...DEFAULTS }
  try {
    // 旧版分散的存储键迁移到统一设置里
    const legacyTheme = localStorage.getItem('goreview.boardTheme')
    const legacySync = localStorage.getItem('goreview.syncKaTrain')
    if (isTheme(legacyTheme)) merged.boardTheme = legacyTheme
    if (legacySync !== null) merged.syncKaTrain = legacySync !== 'false'

    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const saved = JSON.parse(raw) as Partial<AppSettings>
      if (isTheme(saved.boardTheme)) merged.boardTheme = saved.boardTheme
      if (typeof saved.mistakeThreshold === 'number' && saved.mistakeThreshold >= 0 && saved.mistakeThreshold <= 15) {
        merged.mistakeThreshold = saved.mistakeThreshold
      }
      if (typeof saved.syncKaTrain === 'boolean') merged.syncKaTrain = saved.syncKaTrain
    }
  } catch {}
  return merged
}

export const settings = reactive(loadSettings())

watch(settings, (value) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...value }))
  } catch {}
}, { deep: true })
