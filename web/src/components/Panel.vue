<template>
  <section class="panel">
    <div class="panel-heading" v-if="title || description || $slots.actions">
      <div>
        <h2 v-if="title">{{ title }}</h2>
        <slot v-else-if="$slots.title" name="title"></slot>
        <p v-if="description">{{ description }}</p>
        <slot v-else-if="$slots.description" name="description"></slot>
      </div>
      <div class="panel-actions" v-if="$slots.actions">
        <slot name="actions"></slot>
      </div>
    </div>
    <div class="panel-body">
      <slot></slot>
    </div>
  </section>
</template>

<script setup lang="ts">
defineProps<{
  title?: string
  description?: string
}>()
</script>

<style scoped>
.panel {
  min-width: 0;
  overflow: hidden;
  background: var(--color-surface);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-lg);
}

.panel-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-4);
  padding: var(--space-5) var(--space-5) var(--space-4);
}

.panel-heading h2 {
  margin: 0;
  font-size: var(--text-md);
  font-weight: 650;
  letter-spacing: -0.015em;
}

.panel-heading p {
  margin: var(--space-1) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--text-xs);
}

.panel-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: var(--space-2);
}

.panel-body {
  min-width: 0;
  padding: var(--space-5);
}

.panel-heading + .panel-body {
  padding-top: 0;
}
</style>
