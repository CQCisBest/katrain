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
      <radialGradient :id="`${uid}-surface`" cx="42%" cy="35%" r="75%">
        <stop offset="0%" :stop-color="theme.surface" />
        <stop offset="100%" :stop-color="theme.surfaceEdge" />
      </radialGradient>
      <pattern :id="`${uid}-texture`" width="28" height="28" patternUnits="userSpaceOnUse">
        <path d="M2 6c6-3 12 3 18 0M8 19c4-2 9 2 14 0" fill="none" :stroke="theme.texture" stroke-width="0.7" opacity="0.28" />
        <circle cx="5" cy="14" r="0.7" :fill="theme.texture" opacity="0.22" />
        <circle cx="21" cy="9" r="0.6" :fill="theme.texture" opacity="0.18" />
      </pattern>
      <radialGradient :id="`${uid}-black`" cx="34%" cy="28%" r="72%">
        <stop offset="0%" :stop-color="theme.blackHighlight" />
        <stop offset="42%" :stop-color="theme.blackMid" />
        <stop offset="100%" :stop-color="theme.blackShadow" />
      </radialGradient>
      <radialGradient :id="`${uid}-white`" cx="34%" cy="28%" r="72%">
        <stop offset="0%" :stop-color="theme.whiteHighlight" />
        <stop offset="58%" :stop-color="theme.whiteMid" />
        <stop offset="100%" :stop-color="theme.whiteShade" />
      </radialGradient>
    </defs>

    <rect :width="svgWidth" :height="svgHeight" rx="12" :fill="`url(#${uid}-surface)`" :stroke="theme.surfaceEdge" stroke-width="1.5" />
    <rect :width="svgWidth" :height="svgHeight" rx="12" :fill="`url(#${uid}-texture)`" />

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
      <text v-for="index in columns" :key="`col-${index}`" :x="pointX(index - 1)" :y="padding - 11" text-anchor="middle">{{ columnLabel(index - 1) }}</text>
      <text v-for="index in rows" :key="`row-${index}`" :x="padding - 14" :y="pointY(index - 1) + 4" text-anchor="middle">{{ rows - index + 1 }}</text>
      <text v-for="index in columns" :key="`col-bottom-${index}`" :x="pointX(index - 1)" :y="svgHeight - 9" text-anchor="middle">{{ columnLabel(index - 1) }}</text>
      <text v-for="index in rows" :key="`row-right-${index}`" :x="svgWidth - 10" :y="pointY(index - 1) + 4" text-anchor="middle">{{ rows - index + 1 }}</text>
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
            :stroke="stone === 'B' ? theme.blackStroke : theme.whiteStroke"
            :class="stone === 'B' ? 'black' : 'white'"
          />
          <circle
            :cx="pointX(columnIndex) - step * 0.13"
            :cy="pointY(rowIndex) - step * 0.15"
            :r="step * 0.13"
            :fill="stone === 'B' ? theme.blackHighlight : theme.whiteHighlight"
            opacity="0.35"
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
        :stroke="position.to_move === 'B' ? theme.blackStroke : theme.whiteStroke"
      />
      <circle
        :cx="pointX(hoverPoint.x) - step * 0.13"
        :cy="pointY(rows - 1 - hoverPoint.y) - step * 0.15"
        :r="step * 0.13"
        :fill="position.to_move === 'B' ? theme.blackHighlight : theme.whiteHighlight"
        class="ghost-highlight"
      />
    </g>

    <g class="move-markers">
      <g
        v-for="marker in orderedMarks"
        :key="marker.id"
        :class="['board-marker', `marker-${marker.kind}`, `tone-${marker.tone || 'neutral'}`]"
      >
        <template v-if="marker.x !== null && marker.y !== null">
          <circle
            v-if="marker.kind === 'policy' || marker.kind === 'candidate'"
            :cx="pointX(marker.x)"
            :cy="pointY(rows - 1 - marker.y)"
            :r="step * (marker.radius || 0.3)"
            :opacity="marker.opacity ?? 0.55"
            class="marker-fill"
          />
          <circle
            v-else
            :cx="pointX(marker.x)"
            :cy="pointY(rows - 1 - marker.y)"
            :r="step * (marker.radius || 0.45)"
            class="marker-ring"
          />
          <path
            v-if="marker.kind === 'actual'"
            :d="crossPath(marker.x, rows - 1 - marker.y)"
            class="marker-cross"
          />
          <text
            v-if="marker.label"
            :x="pointX(marker.x) + step * 0.34"
            :y="pointY(rows - 1 - marker.y) - step * 0.34"
            class="marker-label"
          >{{ marker.label }}</text>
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
import { boardThemes, loadBoardTheme, type BoardThemeName } from '../utils/boardTheme'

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
const theme = computed(() => boardThemes[props.theme || loadBoardTheme()])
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

function crossPath(x: number, y: number) {
  const offset = step * 0.12
  const cx = pointX(x)
  const cy = pointY(y)
  return `M ${cx - offset} ${cy - offset} L ${cx + offset} ${cy + offset} M ${cx + offset} ${cy - offset} L ${cx - offset} ${cy + offset}`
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
  filter: drop-shadow(0 12px 24px rgba(38, 40, 38, 0.12));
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
  font-family: var(--font-mono);
  font-size: 11px;
}

.stones circle {
  stroke-width: 1;
  filter: drop-shadow(0 1.5px 1px rgba(0, 0, 0, 0.28));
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
  stroke-width: 1.5;
}

.board-marker.tone-success .marker-fill {
  fill: #5f9b78;
  stroke: #3f7658;
}

.board-marker.tone-danger .marker-fill {
  fill: #c66b5f;
  stroke: #a84f45;
}

.board-marker.tone-neutral .marker-fill {
  fill: #7b8b91;
  stroke: #5d6c72;
}

.board-marker .marker-ring {
  fill: #6aa783;
  fill-opacity: 0.2;
  stroke: #3f7658;
  stroke-width: 3;
}

.board-marker.marker-actual .marker-ring {
  fill: #c66b5f;
  fill-opacity: 0.12;
  stroke: #a84f45;
  stroke-dasharray: 6 4;
}

.board-marker .marker-cross {
  fill: none;
  stroke: #a84f45;
  stroke-width: 3;
  stroke-linecap: round;
}

.board-marker .marker-label {
  fill: #2f5f46;
  stroke: rgba(255, 255, 255, 0.92);
  stroke-width: 4;
  paint-order: stroke;
  font-family: var(--font-sans);
  font-size: 11px;
  font-weight: 700;
}

.board-marker.marker-actual .marker-label {
  fill: #943f37;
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
