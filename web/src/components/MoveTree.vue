<script setup lang="ts">
import { computed } from 'vue'
import type { GameTreeNode } from '../types'

const props = defineProps<{
  root: GameTreeNode | null
  currentDepth: number
}>()

const emit = defineEmits<{
  selectMainline: [depth: number]
  previewBranch: [payload: { baseDepth: number; moves: string[]; label: string }]
}>()

const COL = 30
const ROW = 20
const RADIUS = 7
const PAD = 16

interface PlacedNode {
  key: string
  node: GameTreeNode
  depth: number
  x: number
  y: number
  mainlinePrefix: number
  moves: string[]
}

interface PlacedLink {
  key: string
  x1: number
  y1: number
  x2: number
  y2: number
  mainline: boolean
}

const layout = computed(() => {
  const nodes: PlacedNode[] = []
  const links: PlacedLink[] = []
  if (!props.root) return { nodes, links, width: 0, height: 0 }

  const rowOf = new Map<GameTreeNode, number>()
  let leafCursor = 0
  let maxDepth = 0

  function assignRows(node: GameTreeNode, depth: number): number {
    maxDepth = Math.max(maxDepth, depth)
    let y: number
    if (node.children.length === 0) {
      y = leafCursor++
    } else {
      const ys = node.children.map((child) => assignRows(child, depth + 1))
      y = (ys[0] + ys[ys.length - 1]) / 2
    }
    rowOf.set(node, y)
    return y
  }
  assignRows(props.root, 0)

  let indexCursor = 0

  function place(node: GameTreeNode, depth: number, parent: PlacedNode | null) {
    const moves = parent ? [...parent.moves, ...(node.gtp ? [node.gtp] : [])] : (node.gtp ? [node.gtp] : [])
    let mainlinePrefix: number
    if (!parent) {
      mainlinePrefix = 0
    } else if (parent.mainlinePrefix === parent.depth) {
      mainlinePrefix = parent.mainlinePrefix + (node.mainline ? 1 : 0)
    } else {
      mainlinePrefix = parent.mainlinePrefix
    }
    const self: PlacedNode = {
      key: `n${indexCursor++}`,
      node,
      depth,
      x: PAD + depth * COL,
      y: PAD + (rowOf.get(node) ?? 0) * ROW,
      mainlinePrefix,
      moves,
    }
    nodes.push(self)
    if (parent) {
      links.push({ key: `${parent.key}-${self.key}`, x1: parent.x, y1: parent.y, x2: self.x, y2: self.y, mainline: node.mainline })
    }
    for (const child of node.children) place(child, depth + 1, self)
  }
  place(props.root, 0, null)

  return {
    nodes,
    links,
    width: PAD * 2 + maxDepth * COL,
    height: PAD * 2 + Math.max(leafCursor - 1, 1) * ROW,
  }
})

const winrateStops = [
  { wr: 0, hue: 4 },
  { wr: 25, hue: 24 },
  { wr: 45, hue: 48 },
  { wr: 55, hue: 92 },
  { wr: 75, hue: 160 },
  { wr: 100, hue: 217 },
]

function nodeColor(node: GameTreeNode): string {
  if (node.winrate === null || node.winrate === undefined) return 'hsl(205 10% 62%)'
  const wr = Math.max(0, Math.min(100, node.winrate))
  let lower = winrateStops[0]
  let upper = winrateStops[winrateStops.length - 1]
  for (let i = 1; i < winrateStops.length; i += 1) {
    if (wr <= winrateStops[i].wr) {
      lower = winrateStops[i - 1]
      upper = winrateStops[i]
      break
    }
  }
  const ratio = upper.wr === lower.wr ? 0 : (wr - lower.wr) / (upper.wr - lower.wr)
  const hue = Math.round(lower.hue + (upper.hue - lower.hue) * ratio)
  return `hsl(${hue} 62% 46%)`
}

function isCurrent(node: GameTreeNode, depth: number): boolean {
  return node.mainline && depth === props.currentDepth
}

function nodeTitle(item: PlacedNode): string {
  const head = item.node.gtp ? `第 ${item.depth} 手 ${item.node.gtp}` : '初始局面'
  const wr = item.node.winrate === null || item.node.winrate === undefined ? '' : ` · 黑胜率 ${item.node.winrate.toFixed(1)}%`
  return `${head}${wr}`
}

function onNodeClick(item: PlacedNode) {
  if (item.node.mainline) {
    emit('selectMainline', item.depth)
    return
  }
  const baseDepth = item.mainlinePrefix
  emit('previewBranch', { baseDepth, moves: item.moves.slice(baseDepth), label: item.node.gtp || '' })
}
</script>

<template>
  <div class="move-tree">
    <div v-if="!root" class="tree-empty">暂无着法树数据。</div>
    <template v-else>
      <svg :width="layout.width" :height="layout.height" role="img" aria-label="着法树">
        <line
          v-for="link in layout.links"
          :key="link.key"
          :x1="link.x1"
          :y1="link.y1"
          :x2="link.x2"
          :y2="link.y2"
          :class="link.mainline ? 'link-mainline' : 'link-branch'"
        />
        <g
          v-for="item in layout.nodes"
          :key="item.key"
          class="tree-node"
          :class="{ current: isCurrent(item.node, item.depth), branch: item.node.children.length > 1 }"
          @click="onNodeClick(item)"
        >
          <title>{{ nodeTitle(item) }}</title>
          <circle :cx="item.x" :cy="item.y" :r="isCurrent(item.node, item.depth) ? RADIUS + 2 : RADIUS" :fill="nodeColor(item.node)" />
          <circle v-if="isCurrent(item.node, item.depth)" :cx="item.x" :cy="item.y" :r="RADIUS + 4.5" class="current-ring" />
        </g>
      </svg>
      <p v-if="root.truncated" class="tree-note">分支过多，树已截断显示。</p>
    </template>
  </div>
</template>

<style scoped>
.move-tree { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.move-tree svg { display: block; }
.link-mainline { stroke: var(--color-text-tertiary); stroke-width: 2.4; }
.link-branch { stroke: var(--color-border-strong); stroke-width: 1.2; }
.tree-node { cursor: pointer; }
.tree-node:hover circle:first-child { stroke: var(--color-text); stroke-width: 1.5; }
.current-ring { fill: none; stroke: var(--color-accent); stroke-width: 2; }
.tree-node.branch circle:first-child { stroke: var(--color-text-secondary); stroke-width: 1.4; stroke-dasharray: 2.4 2; }
.tree-empty, .tree-note { margin: 0; color: var(--color-text-secondary); font-size: 10px; }
</style>
