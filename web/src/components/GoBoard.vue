<template>
  <svg
    class="go-board"
    :class="{ interactive }"
    :viewBox="`0 0 ${svgWidth} ${svgHeight}`"
    role="img"
    :aria-label="`${rows} 路棋盘，共 ${stoneCount} 枚棋子`"
    @pointermove="handlePointerMove"
    @pointerleave="hoverPoint = null"
    @click="handleBoardClick"
  >
    <defs>
      <radialGradient :id="`${uid}-surface`" cx="50%" cy="48%" r="82%">
        <stop offset="0%" :stop-color="theme.surface" />
        <stop offset="78%" :stop-color="theme.surface" />
        <stop offset="100%" :stop-color="theme.surfaceEdge" />
      </radialGradient>
      <pattern :id="`${uid}-texture`" width="28" height="28" patternUnits="userSpaceOnUse">
        <path d="M2 6c6-3 12 3 18 0M8 19c4-2 9 2 14 0" fill="none" :stroke="theme.texture" stroke-width="0.6" opacity="0.18" />
        <circle cx="5" cy="14" r="0.7" :fill="theme.texture" opacity="0.13" />
        <circle cx="21" cy="9" r="0.6" :fill="theme.texture" opacity="0.1" />
      </pattern>
      <radialGradient :id="`${uid}-black`" cx="34%" cy="28%" r="76%">
        <stop offset="0%" :stop-color="theme.blackHighlight" />
        <stop offset="38%" :stop-color="theme.blackMid" />
        <stop offset="82%" :stop-color="theme.blackShadow" />
        <stop offset="100%" stop-color="#000000" />
      </radialGradient>
      <radialGradient :id="`${uid}-white`" cx="34%" cy="28%" r="76%">
        <stop offset="0%" :stop-color="theme.whiteHighlight" />
        <stop offset="52%" :stop-color="theme.whiteMid" />
        <stop offset="84%" :stop-color="theme.whiteShade" />
        <stop offset="100%" :stop-color="theme.whiteStroke" />
      </radialGradient>
    </defs>

    <rect :width="svgWidth" :height="svgHeight" rx="8" :fill="`url(#${uid}-surface)`" :stroke="theme.surfaceEdge" stroke-width="1" />
    <rect :width="svgWidth" :height="svgHeight" rx="8" :fill="`url(#${uid}-texture)`" />

    <g v-if="showTerritory" class="territory-layer">
      <rect
        v-for="cell in territoryCells"
        :key="`territory-${cell.x}-${cell.y}`"
        :x="pointX(cell.x) - step * 0.16"
        :y="pointY(rows - 1 - cell.y) - step * 0.16"
        :width="step * 0.32"
        :height="step * 0.32"
        rx="2.5"
        :fill="cell.owner === 'B' ? theme.blackMid : theme.whiteMid"
        :stroke="theme.grid"
        stroke-opacity="0.35"
        class="territory-cell"
        :style="{ opacity: 0.38 + cell.strength * 0.32 }"
      />
    </g>

    <g v-if="showTerritory && !position.ownership" class="territory-unavailable" pointer-events="none">
      <rect :x="svgWidth / 2 - 132" :y="svgHeight / 2 - 18" width="264" height="36" rx="8" />
      <text :x="svgWidth / 2" :y="svgHeight / 2 + 5" text-anchor="middle">该局面暂无领地评估数据</text>
    </g>

    <g class="grid-lines">
      <line v-for="index in columns" :key="`v-${index}`" :x1="pointX(index - 1)" :y1="padding" :x2="pointX(index - 1)" :y2="pointY(rows - 1)" />
      <line v-for="index in rows" :key="`h-${index}`" :x1="padding" :y1="pointY(index - 1)" :x2="pointX(columns - 1)" :y2="pointY(index - 1)" />
    </g>

    <g class="star-points">
      <circle v-for="point in starPoints" :key="`${point.x}-${point.y}`" :cx="pointX(point.x)" :cy="pointY(point.y)" :r="step * 0.09" />
    </g>

    <g class="coordinates">
      <text v-for="index in columns" :key="`col-${index}`" :x="pointX(index - 1)" :y="padding - 13" text-anchor="middle">{{ columnLabel(index - 1) }}</text>
      <text v-for="index in rows" :key="`row-${index}`" :x="padding - 18" :y="pointY(index - 1) + 4" text-anchor="middle">{{ rows - index + 1 }}</text>
      <text v-for="index in columns" :key="`col-bottom-${index}`" :x="pointX(index - 1)" :y="svgHeight - 10" text-anchor="middle">{{ columnLabel(index - 1) }}</text>
      <text v-for="index in rows" :key="`row-right-${index}`" :x="svgWidth - 12" :y="pointY(index - 1) + 4" text-anchor="middle">{{ rows - index + 1 }}</text>
    </g>

    <g class="capture-markers">
      <rect
        v-for="point in position.last_capture"
        :key="`capture-${point.x}-${point.y}`"
        :x="pointX(point.x) - step * 0.12"
        :y="pointY(rows - 1 - point.y) - step * 0.12"
        :width="step * 0.24"
        :height="step * 0.24"
        rx="2"
      />
    </g>

    <g class="stones">
      <template v-for="(row, rowIndex) in position.board" :key="`row-${rowIndex}`">
        <g v-for="(stone, columnIndex) in row" v-show="stone" :key="`${columnIndex}-${rowIndex}`">
          <circle
            :cx="pointX(columnIndex)"
            :cy="pointY(rowIndex)"
            :r="step * 0.46"
            :fill="stone === 'B' ? `url(#${uid}-black)` : `url(#${uid}-white)`"
            :class="stone === 'B' ? 'black' : 'white'"
          />
          <circle
            :cx="pointX(columnIndex) - step * 0.14"
            :cy="pointY(rowIndex) - step * 0.16"
            :r="step * 0.15"
            :fill="stone === 'B' ? theme.blackHighlight : theme.whiteHighlight"
            opacity="0.5"
            class="stone-highlight"
          />
        </g>
      </template>
    </g>

    <g v-if="showTerritory" class="dead-stones">
      <rect
        v-for="point in deadStones"
        :key="`dead-${point.x}-${point.y}`"
        :x="pointX(point.x) - step * 0.15"
        :y="pointY(rows - 1 - point.y) - step * 0.15"
        :width="step * 0.3"
        :height="step * 0.3"
        rx="2.5"
        :fill="point.owner === 'B' ? theme.blackMid : theme.whiteMid"
        :stroke="theme.grid"
        stroke-opacity="0.55"
        class="dead-stone-mark"
      />
    </g>

    <g v-if="interactive && hoverPoint && isEmptyPoint(hoverPoint)" class="ghost-stone">
      <circle
        :cx="pointX(hoverPoint.x)"
        :cy="pointY(rows - 1 - hoverPoint.y)"
        :r="step * 0.46"
        :fill="position.to_move === 'B' ? `url(#${uid}-black)` : `url(#${uid}-white)`"
      />
      <circle
        :cx="pointX(hoverPoint.x) - step * 0.14"
        :cy="pointY(rows - 1 - hoverPoint.y) - step * 0.16"
        :r="step * 0.15"
        :fill="position.to_move === 'B' ? theme.blackHighlight : theme.whiteHighlight"
        class="ghost-highlight"
      />
    </g>

    <g class="move-markers">
      <g
        v-for="marker in orderedMarks"
        :key="marker.id"
        :class="['board-marker', `marker-${marker.kind}`]"
      >
        <template v-if="marker.x !== null && marker.y !== null">
          <circle
            v-if="marker.kind === 'policy'"
            :cx="pointX(marker.x)"
            :cy="pointY(rows - 1 - marker.y)"
            :r="step * (marker.radius || 0.3)"
            :opacity="marker.opacity ?? 0.55"
            class="marker-fill"
          />
          <template v-else>
            <circle
              :cx="pointX(marker.x)"
              :cy="pointY(rows - 1 - marker.y)"
              :r="step * 0.46"
              :fill="badgeColor(marker.loss)"
              class="badge-disc"
            />
            <text
              v-if="marker.winrate !== undefined && marker.winrate !== null"
              :x="pointX(marker.x)"
              :y="pointY(rows - 1 - marker.y) - (marker.visits ? step * 0.06 : -step * 0.12)"
              class="badge-value"
            >{{ formatWinrate(marker.winrate) }}</text>
            <text
              v-if="marker.winrate !== undefined && marker.winrate !== null && marker.visits"
              :x="pointX(marker.x)"
              :y="pointY(rows - 1 - marker.y) + step * 0.24"
              class="badge-visits"
            >{{ formatVisits(marker.visits) }}</text>
          </template>
        </template>
      </g>
    </g>

    <circle
      v-if="position.last_move?.x !== null && position.last_move?.x !== undefined"
      :cx="pointX(position.last_move.x)"
      :cy="pointY(rows - 1 - position.last_move.y!)"
      :r="step * 0.14"
      :fill="theme.lastMove"
      class="last-move"
    />

    <g v-if="moveNumbers?.length" class="move-numbers">
      <text
        v-for="move in moveNumbers"
        :key="`number-${move.x}-${move.y}`"
        :x="pointX(move.x)"
        :y="pointY(rows - 1 - move.y)"
        text-anchor="middle"
        dominant-baseline="central"
        :fill="moveNumberColor(move)"
      >{{ move.number }}</text>
    </g>
  </svg>
</template>

<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import type { BoardMarker, SnapshotPosition } from '../types'
import { boardThemes, type BoardThemeName } from '../utils/boardTheme'
import { settings } from '../composables/useSettings'

interface BoardMoveNumber {
  x: number
  y: number
  number: number
}

const props = defineProps<{
  position: SnapshotPosition
  theme?: BoardThemeName
  marks?: BoardMarker[]
  interactive?: boolean
  showTerritory?: boolean
  moveNumbers?: BoardMoveNumber[]
}>()
const emit = defineEmits<{ boardClick: [point: { x: number; y: number }] }>()

const uid = useId().replace(/:/g, '')
const hoverPoint = ref<{ x: number; y: number } | null>(null)
const theme = computed(() => boardThemes[props.theme || settings.boardTheme])
const padding = 34
const step = 38
const rows = computed(() => props.position.board.length)
const columns = computed(() => props.position.board[0]?.length || 0)
const svgWidth = computed(() => padding * 2 + Math.max(columns.value - 1, 1) * step)
const svgHeight = computed(() => padding * 2 + Math.max(rows.value - 1, 1) * step)
const stoneCount = computed(() => props.position.board.flat().filter(Boolean).length)
const markerOrder = { policy: 0, candidate: 1, recommended: 2, actual: 3 }
const orderedMarks = computed(() => [...(props.marks || [])]
  .filter((marker) => marker.x !== null && marker.y !== null)
  .sort((a, b) => markerOrder[a.kind] - markerOrder[b.kind]))
const territoryCells = computed(() => {
  if (!props.showTerritory || !props.position.ownership) return []
  const cells: { x: number; y: number; owner: 'B' | 'W'; strength: number }[] = []
  props.position.board.forEach((row, rowIndex) => {
    row.forEach((stone, x) => {
      const value = props.position.ownership?.[rowIndex * columns.value + x]
      if (stone || typeof value !== 'number' || Math.abs(value) < 0.05) return
      cells.push({
        x,
        y: rows.value - 1 - rowIndex,
        owner: value > 0 ? 'B' : 'W',
        strength: Math.min(1, Math.abs(value)),
      })
    })
  })
  return cells
})
const deadStones = computed(() => {
  if (!props.showTerritory || !props.position.ownership || props.position.ownership_exact === false) return []
  const points: { x: number; y: number; owner: 'B' | 'W' }[] = []
  props.position.board.forEach((row, rowIndex) => {
    row.forEach((stone, x) => {
      const value = props.position.ownership?.[rowIndex * columns.value + x]
      if (!stone || typeof value !== 'number' || Math.abs(value) < 0.6) return
      if ((stone === 'B' && value < 0) || (stone === 'W' && value > 0)) {
        points.push({ x, y: rows.value - 1 - rowIndex, owner: value > 0 ? 'B' : 'W' })
      }
    })
  })
  return points
})

const starPoints = computed(() => {
  const candidates = (size: number) => size >= 13 ? [3, Math.floor(size / 2), size - 4] : size >= 9 ? [2, Math.floor(size / 2), size - 4] : []
  return candidates(columns.value).flatMap((x) => candidates(rows.value).map((y) => ({ x, y })))
})

function pointX(index: number) {
  return padding + index * step
}

function pointY(index: number) {
  return padding + index * step
}

function columnLabel(index: number) {
  const alphabet = 'ABCDEFGHJKLMNOPQRST'
  return alphabet[index] || String(index + 1)
}

/* 色相随目数损失连续滑动：蓝(最优)→青绿→绿→黄→橙→红(崩溃)，饱和度与明度同步微调 */
const lossColorStops = [
  { loss: 0, hue: 217, sat: 62, light: 46 },
  { loss: 1, hue: 186, sat: 52, light: 42 },
  { loss: 2, hue: 140, sat: 44, light: 40 },
  { loss: 4, hue: 68, sat: 58, light: 42 },
  { loss: 7, hue: 32, sat: 74, light: 47 },
  { loss: 12, hue: 4, sat: 68, light: 44 },
]

function badgeColor(loss: number | null | undefined) {
  if (loss === null || loss === undefined) return 'hsl(200 12% 46%)'
  const clamped = Math.max(0, Math.min(12, loss))
  let lower = lossColorStops[0]
  let upper = lossColorStops[lossColorStops.length - 1]
  for (let i = 1; i < lossColorStops.length; i += 1) {
    if (clamped <= lossColorStops[i].loss) {
      lower = lossColorStops[i - 1]
      upper = lossColorStops[i]
      break
    }
  }
  const ratio = upper.loss === lower.loss ? 0 : (clamped - lower.loss) / (upper.loss - lower.loss)
  const mix = (a: number, b: number) => Math.round(a + (b - a) * ratio)
  return `hsl(${mix(lower.hue, upper.hue)} ${mix(lower.sat, upper.sat)}% ${mix(lower.light, upper.light)}%)`
}

function formatWinrate(value: number) {
  return `${value.toFixed(1)}%`
}

function formatVisits(value: number) {
  return value >= 1000 ? `${(value / 1000).toFixed(1)}k` : String(Math.round(value))
}

function moveNumberColor(move: BoardMoveNumber) {
  const stone = props.position.board[rows.value - 1 - move.y]?.[move.x]
  return stone === 'B' ? '#f4f0e5' : '#242824'
}

function eventPoint(event: MouseEvent | PointerEvent) {
  const svg = event.currentTarget as SVGSVGElement
  const matrix = svg.getScreenCTM()
  if (!matrix) return null
  const point = svg.createSVGPoint()
  point.x = event.clientX
  point.y = event.clientY
  const local = point.matrixTransform(matrix.inverse())
  const x = Math.round((local.x - padding) / step)
  const displayY = Math.round((local.y - padding) / step)
  const y = rows.value - 1 - displayY
  if (x < 0 || x >= columns.value || y < 0 || y >= rows.value) return null
  return { x, y }
}

function isEmptyPoint(point: { x: number; y: number }) {
  const row = props.position.board.length - 1 - point.y
  return !props.position.board[row]?.[point.x]
}

function handlePointerMove(event: PointerEvent) {
  if (!props.interactive) return
  hoverPoint.value = eventPoint(event)
}

function handleBoardClick(event: MouseEvent) {
  if (!props.interactive) return
  const point = eventPoint(event)
  if (point) emit('boardClick', point)
}
</script>

<style scoped>
.go-board {
  display: block;
  width: 100%;
  max-height: 720px;
  margin: 0 auto;
  filter: drop-shadow(0 8px 20px rgba(38, 40, 38, 0.1));
}

.go-board.interactive {
  cursor: default;
}

.ghost-stone {
  opacity: 0.46;
  pointer-events: none;
  filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.18));
}

.ghost-stone circle {
  stroke-width: 1;
}

.ghost-stone .ghost-highlight {
  opacity: 0.35;
  stroke: none;
  filter: none;
}

.grid-lines line {
  stroke: v-bind('theme.grid');
  stroke-width: 1;
}

.star-points circle {
  fill: v-bind('theme.star');
}

.coordinates text {
  fill: v-bind('theme.coordinate');
  font-family: var(--font-sans);
  font-size: 10px;
  font-weight: 500;
}

.stones circle {
  filter: drop-shadow(0 2px 2.5px rgba(0, 0, 0, 0.32));
}

.stones .stone-highlight {
  stroke: none;
  filter: none;
  pointer-events: none;
}

.move-markers {
  pointer-events: none;
}

.board-marker .marker-fill {
  fill: #7b8b91;
  stroke: #5d6c72;
  stroke-width: 1.5;
}

.badge-disc {
  fill-opacity: 0.94;
  stroke: none;
  filter: drop-shadow(0 1.5px 2.5px rgba(0, 0, 0, 0.25));
}

.badge-value {
  fill: #ffffff;
  font-family: var(--font-sans);
  font-size: 10.5px;
  font-weight: 700;
  text-anchor: middle;
}

.badge-visits {
  fill: rgba(255, 255, 255, 0.92);
  font-family: var(--font-sans);
  font-size: 8px;
  font-weight: 600;
  text-anchor: middle;
}

.last-move {
  stroke: rgba(255, 255, 255, 0.7);
  stroke-width: 1;
}

.capture-markers rect {
  fill: v-bind('theme.capture');
  opacity: 0.8;
}

.territory-layer,
.dead-stones,
.move-numbers {
  pointer-events: none;
}

.territory-cell {
  stroke-width: 1;
}

.territory-unavailable rect {
  fill: var(--color-surface);
  stroke: var(--color-border);
}

.territory-unavailable text {
  fill: var(--color-text-secondary);
  font-family: var(--font-sans);
  font-size: 12px;
}

.dead-stone-mark {
  opacity: 0.92;
  filter: drop-shadow(0 1px 1px rgba(0, 0, 0, 0.22));
}

.move-numbers text {
  stroke: rgba(255, 255, 255, 0.28);
  stroke-width: 0.7;
  paint-order: stroke;
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
}
</style>
