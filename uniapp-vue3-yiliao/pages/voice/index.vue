<template>
  <AIVoiceCall @close="goBack" />
</template>

<script setup>
import AIVoiceCall from './AIVoiceCall.vue'

function goBack() {
  uni.navigateBack({ delta: 1 })
}
</script>
