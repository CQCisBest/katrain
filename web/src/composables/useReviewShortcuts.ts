import { onBeforeUnmount, onMounted } from 'vue'

export interface ReviewShortcutHandlers {
  enabled?: () => boolean
  inVariation: () => boolean
  stepVariation: (delta: number) => void
  moveBy: (delta: number) => void
  home: () => void
  end: () => void
  jumpKeyMove: (direction: -1 | 1) => void
  follow: () => void
  escape: () => void
}

export function useReviewShortcuts(handlers: ReviewShortcutHandlers) {
  function handleKeydown(event: KeyboardEvent) {
    const target = event.target
    if (target instanceof Element && target.matches('input, textarea, select, [contenteditable="true"]')) return
    if (handlers.enabled && !handlers.enabled()) return
    const big = event.shiftKey ? 10 : 1
    if (event.key === 'Escape') {
      event.preventDefault()
      handlers.escape()
    } else if (event.key === 'ArrowRight') {
      event.preventDefault()
      if (handlers.inVariation()) handlers.stepVariation(big)
      else handlers.moveBy(big)
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault()
      if (handlers.inVariation()) handlers.stepVariation(-big)
      else handlers.moveBy(-big)
    } else if (event.key === 'Home') {
      event.preventDefault()
      handlers.home()
    } else if (event.key === 'End') {
      event.preventDefault()
      handlers.end()
    } else if (event.key.toLowerCase() === 'n') {
      event.preventDefault()
      handlers.jumpKeyMove(1)
    } else if (event.key.toLowerCase() === 'p') {
      event.preventDefault()
      handlers.jumpKeyMove(-1)
    } else if (event.key.toLowerCase() === 'f') {
      event.preventDefault()
      handlers.follow()
    }
  }

  onMounted(() => document.addEventListener('keydown', handleKeydown))
  onBeforeUnmount(() => document.removeEventListener('keydown', handleKeydown))
}
