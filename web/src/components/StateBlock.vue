<template>
  <div class="state-block" :class="variant" role="status">
    <span v-if="variant === 'loading'" class="spinner" aria-hidden="true"></span>
    <svg v-else class="state-icon" viewBox="0 0 24 24" aria-hidden="true">
      <path v-if="variant === 'error'" d="M12 9v4m0 4h.01M10.3 3.7 2.6 17a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z" />
      <path v-else d="M4 7h16M4 12h10M4 17h7" />
    </svg>
    <h2>{{ title }}</h2>
    <p>{{ description }}</p>
    <button v-if="variant === 'error'" class="button button-secondary" type="button" @click="emit('retry')">
      重试
    </button>
  </div>
</template>

<script setup lang="ts">
const emit = defineEmits<{ retry: [] }>()

defineProps<{
  variant: 'loading' | 'empty' | 'error'
  title: string
  description?: string
}>()
</script>

<style scoped>
.state-block {
  display: flex;
  min-height: 240px;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  padding: var(--space-6);
  text-align: center;
  background: var(--color-surface);
  border: var(--border-width) solid var(--color-border);
  border-radius: var(--radius-lg);
}

.spinner {
  width: 24px;
  height: 24px;
  margin-bottom: var(--space-4);
  border: 2px solid var(--color-border);
  border-top-color: var(--color-accent);
  border-radius: 50%;
  animation: spin 0.8s linear infinite;
}

.state-icon {
  width: 28px;
  height: 28px;
  margin-bottom: var(--space-4);
  fill: none;
  stroke: var(--color-text-tertiary);
  stroke-width: 1.5;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.error .state-icon {
  stroke: var(--color-danger);
}

.state-block h2 {
  margin: 0;
  font-size: var(--text-md);
  font-weight: 600;
}

.state-block p {
  max-width: 440px;
  margin: var(--space-2) 0 0;
  color: var(--color-text-secondary);
  font-size: var(--text-sm);
}

.state-block .button {
  margin-top: var(--space-4);
}

@keyframes spin {
  to { transform: rotate(360deg); }
}
</style>
