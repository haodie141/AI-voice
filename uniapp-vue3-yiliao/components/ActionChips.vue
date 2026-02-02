<template>
  <view class="chips-scroll">
    <scroll-view scroll-x class="chips-container" :show-scrollbar="false">
      <view 
        v-for="(chip, index) in chips" 
        :key="index" 
        class="chip-item"
        :class="{ active: chip.active }"
        @click="$emit('click', chip)"
      >
        <view class="chip-icon">
          <svg v-if="chip.type === 'reasoning'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5"/></svg>
          <svg v-else-if="chip.type === 'image'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
          <svg v-else-if="chip.type === 'voice'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>
          <svg v-else-if="chip.type === 'video'" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="23 7 16 12 23 17 23 7"/><rect x="1" y="5" width="15" height="14" rx="2" ry="2"/></svg>
          <!-- AI 建议图标 -->
          <svg v-else-if="chip.type === 'suggestion'" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#818cf8" stroke-width="2.5"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/></svg>
        </view>
        <text class="chip-text">{{ chip.label }}</text>
      </view>
    </scroll-view>
  </view>
</template>

<script setup>
const props = defineProps({
  chips: {
    type: Array,
    default: () => [
      { label: '深度思考', type: 'reasoning' },
      { label: '心灯 P图', type: 'image' },
      { label: '打电话', type: 'voice' },
      { label: '视频通话', type: 'video' }
    ]
  }
})

defineEmits(['click'])
</script>

<style scoped>
.chips-scroll {
  padding: 6px 0;
  margin-bottom: 4px;
}

.chips-container {
  white-space: nowrap;
  width: 100%;
  padding: 0 16px;
  box-sizing: border-box;
}

.chip-item {
  display: inline-flex;
  align-items: center;
  background-color: #f2f2f7;
  border: 1px solid transparent;
  padding: 5px 12px;
  border-radius: 10px;
  margin-right: 10px;
  gap: 4px;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.chip-item:last-child {
  margin-right: 32px;
}

.chip-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #1a1a1b;
  opacity: 0.9;
}

.chip-text {
  font-size: 13px;
  color: #1a1a1b;
  font-weight: 500;
  line-height: 1;
}
</style>
