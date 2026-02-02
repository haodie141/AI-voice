<template>
  <view class="message-wrapper" :class="[isUser ? 'user' : 'ai']">
    <view v-if="!isUser" class="avatar-box">
      <view class="avatar ai-avatar">
        <image :src="aiAvatarSrc" class="avatar-img" mode="aspectFill" @error="handleAvatarError" />
      </view>
    </view>
    <view class="content-box">
      <view class="bubble" :class="{ 
        'with-actions': !isUser && showActions,
        'thinking': !isUser && isThinking(content)
      }">
        <block v-if="isThinking(content)">
          <view class="thinking-loader">
            <view class="dot"></view>
            <view class="dot"></view>
            <view class="dot"></view>
          </view>
        </block>
        <block v-else-if="isImage(content)">
          <image :src="content" mode="widthFix" class="bubble-image" @click="previewImage(content)" />
        </block>
        <block v-else>
          <rich-text :nodes="formatContent(content)" class="text"></rich-text>
        </block>
        
        <!-- AI Actions Tray (Image 3) -->
        <view v-if="!isUser && showActions && content" class="actions-tray">
          <view class="action-btn" @click="$emit('action', 'copy')">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
          </view>
          <view class="action-btn" @click="$emit('action', 'voice')">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"/></svg>
          </view>
          <view class="action-btn" @click="$emit('action', 'favorite')">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          </view>
          <view class="action-btn" @click="$emit('action', 'share')">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>
          </view>
          <view class="spacer"></view>
          <view class="action-btn refresh" @click="$emit('action', 'refresh')">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          </view>
        </view>
      </view>
    </view>
    <view v-if="isUser" class="avatar-box">
      <view class="avatar user-avatar">
        <image :src="userAvatarSrc" class="avatar-img" mode="aspectFill" @error="handleAvatarError" />
      </view>
    </view>
  </view>
</template>

<script setup>
const props = defineProps({
  content: String,
  isUser: Boolean,
  showActions: {
    type: Boolean,
    default: true
  }
})

const aiAvatarSrc =
  'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48ZGVmcz48bGluZWFyR3JhZGllbnQgaWQ9ImciIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiM2QkJDRkYiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM0RkQxRDEiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0idXJsKCNnKSIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjZmZmIj7lv4M8L3RleHQ+PC9zdmc+'

const userAvatarSrc =
  'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0iI0UyRTNFOCIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjNkI2QjdCIj7nlKjmiLc8L3RleHQ+PC9zdmc+'

defineEmits(['action'])

function isThinking(text) {
  return text === '...' || text === '正在深度思考中...' || text === '正在为您绘图...'
}

function isImage(text) {
  if (!text) return false
  return /^(http|https):\/\/.*\.(jpg|jpeg|png|gif|webp|bmp)$/i.test(text.trim())
}

function previewImage(url) {
  uni.previewImage({
    urls: [url]
  })
}

function handleAvatarError(e) {
  const src = e?.detail?.src || e?.target?.src
  console.warn('Avatar image failed to load, path:', src)
}

function formatContent(text) {
  if (!text) return ''
  // 简单的 Markdown 解析：换行符转 <br/>, **文字** 转 <b>文字</b>
  let html = text
    .replace(/\n/g, '<br/>')
    .replace(/\*\*(.*?)\*\*/g, '<b>$1</b>')
  return html
}
</script>

<style scoped>
.bubble-image {
  max-width: 100%;
  border-radius: 8px;
  display: block;
}
.message-wrapper {
  display: flex;
  margin-bottom: 20px;
  padding: 0 16px;
}

.user {
  flex-direction: row;
  justify-content: flex-end;
}

.ai {
  flex-direction: row;
  justify-content: flex-start;
}

.avatar-box {
  width: 36px;
  flex-shrink: 0;
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.avatar-img {
  width: 100%;
  height: 100%;
}

.ai-avatar {
  background-color: #f2f2f7;
  background: linear-gradient(135deg, #a5b4fc 0%, #818cf8 100%);
}

.user-avatar {
  background-color: #007aff;
}

.content-box {
  max-width: 75%;
  margin: 0 8px;
}

.bubble {
  padding: 12px 16px;
  font-size: 16px;
  line-height: 1.5;
  word-wrap: break-word;
  position: relative;
  transition: all 0.3s ease;
}

.thinking-loader {
  display: flex;
  gap: 4px;
  padding: 4px 0;
}

.thinking-loader .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: #8e8e93;
  animation: jump 1.4s infinite ease-in-out both;
}

.thinking-loader .dot:nth-child(1) { animation-delay: -0.32s; }
.thinking-loader .dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes jump {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

.bubble.thinking {
  background-color: rgba(242, 242, 247, 0.5) !important;
}

.user .bubble {
  background-color: #007aff;
  color: #ffffff;
  border-radius: 18px 2px 18px 18px;
}

.ai .bubble {
  background-color: #f2f2f7;
  color: #1a1a1b;
  border-radius: 2px 18px 18px 18px;
}

.actions-tray {
  display: flex;
  align-items: center;
  margin-top: 4px;
  padding-top: 4px;
  opacity: 0.8;
}

.action-btn {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 2px;
  border-radius: 6px;
  transition: all 0.2s;
}

.action-btn:active {
  background-color: rgba(0, 0, 0, 0.05);
  transform: scale(0.9);
}

.action-btn.refresh {
  margin-left: 0;
}

.spacer {
  flex: 1;
}

.text {
  display: block;
}
</style>
