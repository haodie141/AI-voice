<template>
  <view class="settings-page">
    <!-- Header -->
    <view class="settings-header">
      <view class="nav-left" @click="goBack">
        <text class="nav-back">←</text>
      </view>
      <text class="nav-title">设置</text>
      <view class="nav-right"></view>
    </view>

    <!-- Settings Content -->
    <scroll-view class="settings-content" scroll-y>
      <!-- User Section -->
      <view class="settings-section">
        <view class="section-header">
          <text class="section-title">用户</text>
        </view>
        <view class="setting-item" @click="handleProfile">
          <view class="item-left">
            <image src="/static/菜单.png" class="item-icon" mode="aspectFit" />
            <text class="item-text">个人资料</text>
          </view>
          <view class="item-right">
            <text class="item-value">想睡懒觉.</text>
            <text class="item-arrow">></text>
          </view>
        </view>
      </view>

      <!-- AI Settings -->
      <view class="settings-section">
        <view class="section-header">
          <text class="section-title">AI</text>
        </view>
        <view class="setting-item" @click="handleModel">
          <view class="item-left">
            <image src="/static/电话.png" class="item-icon" mode="aspectFit" />
            <text class="item-text">模型</text>
          </view>
          <view class="item-right">
            <text class="item-value">DeepSeek-Chat</text>
            <text class="item-arrow">></text>
          </view>
        </view>
        <view class="setting-item">
          <view class="item-left">
            <image src="/static/212喇叭 (1).png" class="item-icon" mode="aspectFit" />
            <text class="item-text">语音播放</text>
          </view>
          <view class="item-right">
            <switch :checked="voiceEnabled" @change="toggleVoice" color="#007aff" />
          </view>
        </view>
        <view class="setting-item">
          <view class="item-left">
            <image src="/static/照相机.png" class="item-icon" mode="aspectFit" />
            <text class="item-text">图片识别</text>
          </view>
          <view class="item-right">
            <switch :checked="imageEnabled" @change="toggleImage" color="#007aff" />
          </view>
        </view>
      </view>

      <!-- Chat Settings -->
      <view class="settings-section">
        <view class="section-header">
          <text class="section-title">对话</text>
        </view>
        <view class="setting-item">
          <view class="item-left">
            <image src="/static/加号.png" class="item-icon" mode="aspectFit" />
            <text class="item-text">快捷回复</text>
          </view>
          <view class="item-right">
            <switch :checked="quickReplyEnabled" @change="toggleQuickReply" color="#007aff" />
          </view>
        </view>
        <view class="setting-item" @click="handleHistory">
          <view class="item-left">
            <text class="item-icon">📝</text>
            <text class="item-text">历史记录</text>
          </view>
          <view class="item-right">
            <text class="item-value">全部</text>
            <text class="item-arrow">></text>
          </view>
        </view>
        <view class="setting-item" @click="handleClearHistory">
          <view class="item-left">
            <text class="item-icon">🗑️</text>
            <text class="item-text">清除历史</text>
          </view>
          <view class="item-right">
            <text class="item-arrow">></text>
          </view>
        </view>
      </view>

      <!-- About -->
      <view class="settings-section">
        <view class="section-header">
          <text class="section-title">关于</text>
        </view>
        <view class="setting-item" @click="handleAbout">
          <view class="item-left">
            <text class="item-icon">ℹ️</text>
            <text class="item-text">版本</text>
          </view>
          <view class="item-right">
            <text class="item-value">1.0.0</text>
            <text class="item-arrow">></text>
          </view>
        </view>
        <view class="setting-item" @click="handlePrivacy">
          <view class="item-left">
            <text class="item-text">隐私政策</text>
          </view>
          <view class="item-right">
            <text class="item-arrow">></text>
          </view>
        </view>
      </view>

      <!-- Logout -->
      <view class="logout-item">
        <button class="logout-btn" @click="handleLogout">
          <text class="logout-text">退出登录</text>
        </button>
      </view>
    </scroll-view>
  </view>
</template>

<script setup>
import { ref } from 'vue'

const voiceEnabled = ref(true)
const imageEnabled = ref(true)
const quickReplyEnabled = ref(true)

function goBack() {
  uni.navigateBack()
}

function handleProfile() {
  uni.showToast({ title: '个人资料开发中', icon: 'none' })
}

function handleLogout() {
  uni.showModal({
    title: '确认退出',
    content: '确定要退出登录吗？',
    success: (res) => {
      if (res.confirm) {
        // 清除用户信息
        uni.removeStorageSync('token')
        uni.removeStorageSync('userInfo')
        
        // 显示提示
        uni.showToast({
          title: '已退出登录',
          icon: 'success',
          duration: 1500
        })
        
        // 延迟后跳转到登录页或首页
        setTimeout(() => {
          uni.reLaunch({
            url: '/pages/chat/index'
          })
        }, 1500)
      }
    }
  })
}

function handleModel() {
  uni.showToast({ title: '模型选择开发中', icon: 'none' })
}

function toggleVoice(e) {
  voiceEnabled.value = e.detail.value
  uni.showToast({ 
    title: voiceEnabled.value ? '语音播放已开启' : '语音播放已关闭', 
    icon: 'none' 
  })
}

function toggleImage(e) {
  imageEnabled.value = e.detail.value
  uni.showToast({ 
    title: imageEnabled.value ? '图片识别已开启' : '图片识别已关闭', 
    icon: 'none' 
  })
}

function toggleQuickReply(e) {
  quickReplyEnabled.value = e.detail.value
  uni.showToast({ 
    title: quickReplyEnabled.value ? '快捷回复已开启' : '快捷回复已关闭', 
    icon: 'none' 
  })
}

function handleHistory() {
  uni.showToast({ title: '历史记录开发中', icon: 'none' })
}

function handleClearHistory() {
  uni.showModal({
    title: '确认清除',
    content: '确定要清除所有历史记录吗？此操作不可恢复。',
    success: (res) => {
      if (res.confirm) {
        uni.showToast({ title: '历史记录已清除', icon: 'success' })
      }
    }
  })
}

function handleAbout() {
  uni.showToast({ title: '关于页面开发中', icon: 'none' })
}

function handlePrivacy() {
  uni.showToast({ title: '隐私政策开发中', icon: 'none' })
}
</script>

<style scoped>
.settings-page {
  min-height: 100vh;
  background: #f2f2f7;
}

.settings-header {
  height: 44px;
  background: #ffffff;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
}

.nav-left, .nav-right {
  width: 60px;
  height: 44px;
  display: flex;
  align-items: center;
}

.nav-back {
  font-size: 24px;
  color: #007aff;
  font-weight: 400;
}

.nav-title {
  font-size: 17px;
  font-weight: 600;
  color: #1a1a1b;
}

.settings-content {
  flex: 1;
  padding: 64px 0 20px;
}

.settings-section {
  background: #ffffff;
  margin-bottom: 20px;
}

.section-header {
  padding: 12px 16px 8px;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
}

.section-title {
  font-size: 13px;
  color: #8e8e93;
  font-weight: 500;
}

.setting-item {
  height: 44px;
  padding: 0 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
}

.setting-item:last-child {
  border-bottom: none;
}

.item-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.item-icon {
  width: 20px;
  height: 20px;
}

.item-text {
  font-size: 17px;
  color: #1a1a1b;
}

.item-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.item-value {
  font-size: 17px;
  color: #8e8e93;
}

.item-arrow {
  font-size: 16px;
  color: #c7c7cc;
}

.logout-item {
  margin-top: 20px;
  background: #ffffff;
}

.logout-btn {
  width: 100%;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: none;
}

.logout-text {
  font-size: 17px;
  color: #ff3b30;
  font-weight: 500;
}
</style>
