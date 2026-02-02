<template>
  <view class="page-container">
    <!-- Sidebar Drawer (Custom Overlay to match Image 2) -->
    <view class="sidebar-overlay" :class="{ open: isSidebarOpen }" @click="closeSidebar">
      <view class="sidebar-mask"></view>
      <view class="sidebar-content" @click.stop>
        <!-- Sidebar Search & New -->
        <view class="sidebar-header">
          <view class="search-row">
            <view class="search-box">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#8e8e93" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
              </svg>
              <input type="text" v-model="searchQuery" placeholder="搜索..." class="search-input" />
            </view>
            <view class="new-chat-btn" @click="createNewSession">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1a1a1b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
              </svg>
            </view>
          </view>
        </view>
        
        <!-- Sidebar Menu Items -->
        <scroll-view scroll-y class="sidebar-scroll">
          <view class="menu-group">
            <view class="menu-item active" @click="closeSidebar">
              <view class="menu-icon-box ai-avatar-gradient">
                <image :src="aiAvatarSrc" class="menu-avatar" mode="aspectFill" @error="handleImageError" />
              </view>
              <text class="menu-label">心灯</text>
            </view>
            <view class="menu-item" @click="handleAiCreate">
              <view class="menu-icon-box gray-border">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1a1a1b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><line x1="12" y1="8" x2="12" y2="16"/><line x1="8" y1="12" x2="16" y2="12"/>
                </svg>
              </view>
              <text class="menu-label">AI 创作</text>
            </view>
            <view class="menu-item" @click="handleDiscover">
              <view class="menu-icon-box gray-border">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#1a1a1b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>
                </svg>
              </view>
              <text class="menu-label">发现智能体</text>
            </view>
          </view>
          
          <!-- History Section -->
          <view class="history-section">
            <text class="section-title">最近对话</text>
            <view class="history-list">
              <view 
                v-for="session in filteredSessions" 
                :key="session.id"
                class="history-item" 
                :class="{ selected: chatStore.currentSessionId === session.id }"
                @click="switchAndClose(session.id)"
                @longpress="confirmDelete(session)"
              >
                <text class="history-text">{{ session.title || '无标题对话' }}</text>
              </view>
            </view>
          </view>
        </scroll-view>

        <!-- Sidebar Floating "Back to Heart" Pill -->
        <view class="sidebar-footer-btn-area">
          <view class="back-pill-btn" @click.stop="closeSidebar">
            <view class="mini-pill-avatar">
              <image :src="aiAvatarSrc" class="pill-avatar-img" mode="aspectFill" @error="handleImageError" />
            </view>
            <text class="pill-text">回到心灯</text>
          </view>
        </view>

        <!-- Sidebar User Section -->
        <view class="sidebar-user-footer">
          <view class="user-info-bar">
            <view class="user-avatar-rect">
              <image :src="userAvatarSrc" class="user-avatar-img" mode="aspectFill" @error="handleImageError" />
            </view>
            <text class="user-nickname">想睡懒觉.</text>
            <view class="user-actions">
              <view class="action-icon-btn" @click="handleSidebarAction('grid')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1a1a1b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                  <rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/>
                </svg>
              </view>
              <view class="action-icon-btn" @click="handleSidebarAction('notice')">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#1a1a1b" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>
                </svg>
              </view>
              <view class="action-icon-btn" @click="handleSidebarAction('settings')">
                <image src="/static/设置 (1).png" class="action-icon-img" mode="aspectFit" />
              </view>
            </view>
          </view>
        </view>
      </view>
    </view>

    <!-- Main Page (Reference Image 3) -->
    <view class="main-page">
      <!-- Top Navigation (Image 3) -->
      <view class="main-header">
        <view class="header-left" @click="openDrawer">
          <image src="/static/菜单.png" class="header-icon-img" mode="aspectFit" />
        </view>
        <view class="header-center" @click="handleSessionTitleClick">
          <view class="header-title-box">
            <text class="session-title-text">{{ currentSessionTitle }}</text>
            <text class="chevron-text">▾</text>
          </view>
          <text class="header-desc">内容由 AI 生成</text>
        </view>
        <view class="header-right">
          <view class="header-icon-btn" @click="openVoice">
            <image src="/static/电话.png" class="header-icon-img" mode="aspectFit" />
          </view>
          <view class="header-icon-btn" @click="toggleSpeaker">
            <image :src="isSpeakerOn ? '/static/212喇叭 (1).png' : '/static/212喇叭.png'" class="header-icon-img" mode="aspectFit" />
          </view>
        </view>
      </view>

      <!-- 危机预警提示栏 -->
      <view 
        v-if="chatStore.crisisDetected || chatStore.riskLevel !== 'none'" 
        class="crisis-banner"
        :class="chatStore.riskLevel"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
          <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>
        </svg>
        <text class="crisis-text">
          {{ chatStore.riskLevel === 'high' ? '检测到高风险，建议立即寻求专业医疗救助' : '检测到潜在风险，请注意身心健康' }}
        </text>
        <view class="crisis-call" @click="callEmergency">拨打求助</view>
      </view>

      <!-- Chat Message List Area -->
      <scroll-view 
        scroll-y 
        class="chat-body" 
        :scroll-top="scrollTop" 
        scroll-with-animation
        @scroll="onScroll"
        :show-scrollbar="true"
      >
        <view class="message-list">
          <MessageBubble 
            v-for="(msg, index) in chatStore.messages" 
            :key="index"
            :content="msg.content"
            :isUser="msg.isUser"
            @action="handleMessageAction($event, msg)"
          />
        </view>
      </scroll-view>

      <!-- 回到最新消息按钮 -->
      <view 
        v-if="!isAutoScrolling" 
        class="back-to-bottom" 
        @click="manualScrollToBottom"
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#007aff" stroke-width="2.5">
          <polyline points="7 13 12 18 17 13"/><polyline points="7 6 12 11 17 6"/>
        </svg>
        <text class="back-bottom-text">回到最新</text>
      </view>

      <!-- Main Bottom Area (Image 3) -->
      <view class="main-footer safe-bottom">
        <ActionChips :chips="allChips" @click="onChipClick" />
        
        <view class="input-row-container">
          <view class="camera-btn-box" @click="handleCamera">
            <image src="/static/照相机.png" class="camera-icon-img" mode="aspectFit" />
          </view>
          <view class="input-capsule-bg">
            <textarea 
              auto-height 
              class="chat-textarea" 
              v-model="inputValue" 
              placeholder="发消息..."
              placeholder-class="chat-textarea-placeholder"
              :cursor-spacing="20"
            ></textarea>
            <view class="plus-btn-circle" @click="handlePlus">
              <image src="/static/加号.png" class="plus-icon-img" mode="aspectFit" />
            </view>
          </view>
          
          <!-- Send / Stop Button Outside the Capsule -->
          <view class="input-action-btn-box">
            <view v-if="!chatStore.isGenerating" class="send-btn-wrapper" @click="inputValue.trim() ? send() : null" :class="{ disabled: !inputValue.trim() }">
              <view class="send-arrow-circle" :class="{ disabled: !inputValue.trim() }">
                <text class="send-arrow-text">↑</text>
              </view>
            </view>
            <view v-else class="stop-btn-circle" @click="chatStore.stopGeneration()">
              <view class="stop-inner-square"></view>
            </view>
          </view>
        </view>
      </view>
    </view>

    <!-- Voice Call Overlay -->
    <AIVoiceCall v-if="chatStore.isVoiceCallActive" @close="closeVoice" />
  </view>
</template>

<script setup>
import { ref, computed, nextTick, watch, onMounted } from 'vue'
import { chatStore } from '@/store/chatStore'
import AIVoiceCall from '../voice/AIVoiceCall.vue'
import MessageBubble from '../../components/MessageBubble.vue'
import ActionChips from '../../components/ActionChips.vue'

const inputValue = ref('')
const searchQuery = ref('')
const scrollTop = ref(0)
const isSidebarOpen = ref(false)
const isSpeakerOn = ref(true)

const aiAvatarSrc =
  'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48ZGVmcz48bGluZWFyR3JhZGllbnQgaWQ9ImciIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiM2QkJDRkYiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM0RkQxRDEiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0idXJsKCNnKSIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjZmZmIj7lv4M8L3RleHQ+PC9zdmc+'

const userAvatarSrc =
  'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0iI0UyRTNFOCIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjNkI2QjdCIj7nlKjmiLc8L3RleHQ+PC9zdmc+'


function handleImageError(e) {
  console.warn('Image failed to load:', e)
}

function handleMic() {
  uni.vibrateShort()
  uni.showToast({ title: '语音通话模式已开启', icon: 'none' })
  openVoice()
}

function handlePlus() {
  uni.vibrateShort()
  uni.showToast({ title: '更多功能开发中', icon: 'none' })
}

function handleCamera() {
  uni.chooseImage({
    count: 1,
    success: (res) => {
      uni.showToast({ title: '已选择图片，正在识别...', icon: 'none' })
    }
  })
}

function toggleSpeaker() {
  isSpeakerOn.value = !isSpeakerOn.value
  uni.showToast({ title: isSpeakerOn.value ? '已开启播报' : '已关闭播报', icon: 'none' })
}

function handleSessionTitleClick() {
  uni.showToast({ title: '会话详情', icon: 'none' })
}

function handleAiCreate() {
  uni.showToast({ title: 'AI 创作功能开发中', icon: 'none' })
  closeSidebar()
}

function handleDiscover() {
  uni.showToast({ title: '发现更多智能体', icon: 'none' })
  closeSidebar()
}

function handleSidebarAction(type) {
  uni.vibrateShort()
  if (type === 'settings') {
    uni.navigateTo({
      url: '/pages/settings/index'
    })
  } else {
    const map = {
      grid: '矩阵功能开发中',
      notice: '通知中心为空'
    }
    uni.showToast({ title: map[type], icon: 'none' })
  }
}

// 当前会话标题
const currentSessionTitle = computed(() => {
  const session = chatStore.sessions.find(s => s.id === chatStore.currentSessionId)
  return session ? (session.title || '对话') : '医疗健康咨询助手'
})

// 过滤后的会话列表
const filteredSessions = computed(() => {
  if (!searchQuery.value.trim()) return chatStore.sessions
  return chatStore.sessions.filter(s => 
    (s.title || '').toLowerCase().includes(searchQuery.value.toLowerCase())
  )
})

// 计算合并后的芯片列表（功能按钮 + AI 回复建议）
const allChips = computed(() => {
  const staticChips = [
    { label: '深度思考', type: 'reasoning', active: chatStore.isReasoning },
    { label: '心灯 P图', type: 'image', active: chatStore.isDrawing },
    { label: '打电话', type: 'voice' }
  ]
  // 将 chatStore.quickReplies 转换为 ActionChips 需要的格式
  const suggestionChips = chatStore.quickReplies.map(reply => ({
    label: reply.text,
    type: 'suggestion',
    value: reply.text
  }))
  return [...staticChips, ...suggestionChips]
})

// 监听消息列表变化，自动滚动到底部
watch(() => chatStore.messages.length, () => {
  scrollToBottom()
}, { deep: true })

onMounted(async () => {
  await chatStore.fetchSessions()
  // 如果当前没有 sessionId 且有会话列表，默认加载第一个
  if (!chatStore.currentSessionId && chatStore.sessions.length > 0) {
    chatStore.switchSession(chatStore.sessions[0].id)
  }
})

function openDrawer() {
  uni.vibrateShort()
  isSidebarOpen.value = true
}

function closeSidebar() {
  isSidebarOpen.value = false
}

function switchAndClose(sessionId) {
  chatStore.switchSession(sessionId)
  closeSidebar()
}

function openVoice() {
  uni.vibrateShort()
  chatStore.setVoiceCallActive(true)
}

function closeVoice() {
  chatStore.setVoiceCallActive(false)
}

function onChipClick(chip) {
  uni.vibrateShort()
  if (chip.type === 'reasoning') {
    const nextState = !chatStore.isReasoning
    chatStore.setReasoning(nextState)
    uni.showToast({ 
      title: nextState ? '已开启深度思考' : '已关闭深度思考', 
      icon: 'none' 
    })
  } else if (chip.type === 'image') {
    const nextState = !chatStore.isDrawing
    chatStore.setDrawing(nextState)
    uni.showToast({ 
      title: nextState ? '已开启绘图模式' : '已关闭绘图模式', 
      icon: 'none' 
    })
  } else if (chip.type === 'voice') {
    openVoice()
  } else if (chip.type === 'video') {
    uni.showToast({ title: '视频通话功能开发中', icon: 'none' })
  } else if (chip.type === 'suggestion') {
    inputValue.value = chip.label
    send()
  }
}

function handleMessageAction(action, msg) {
  switch (action) {
    case 'copy':
      uni.setClipboardData({
        data: msg.content,
        success: () => {
          // #ifdef H5
          uni.showToast({ title: '已复制', icon: 'none' })
          // #endif
        }
      })
      break
    case 'voice':
      // 真实播报逻辑：如果后端有 TTS 接口，这里发起请求
      speakText(msg.content)
      break
    case 'refresh':
      // 重新生成逻辑：找到该条 AI 消息之前的那条用户消息
      const msgIndex = chatStore.messages.findIndex(m => m === msg)
      if (msgIndex > 0) {
        const prevMsg = chatStore.messages[msgIndex - 1]
        if (prevMsg.isUser) {
          // 移除当前 AI 消息及其之后的消息（可选，取决于产品设计）
          // 这里我们简单处理：直接用上一条用户消息再次发送
          inputValue.value = prevMsg.content
          send()
        }
      }
      break
    case 'favorite':
      uni.vibrateShort()
      uni.showToast({ title: '已收藏', icon: 'none' })
      break
    case 'share':
      uni.showToast({ title: '分享功能开发中', icon: 'none' })
      break
  }
}

let ttsAudio = null
function speakText(text) {
  if (!text) return
  
  // 如果正在播报，则停止
  if (ttsAudio) {
    ttsAudio.stop()
    ttsAudio = null
    return
  }

  uni.showLoading({ title: '语音合成中...' })
  
  // 模拟 TTS 接口调用
  // 实际项目中可以调用：uni.request({ url: 'TTS_API', data: { text }, ... })
  setTimeout(() => {
    uni.hideLoading()
    uni.showToast({ title: '开始播报', icon: 'none' })
    
    // 这里使用简单的示例：微信小程序或 App 可以使用插件或原生能力
    // #ifdef MP-WEIXIN
    const plugin = requirePlugin('WechatSI')
    plugin.textToSpeech({
      lang: 'zh_CN',
      content: text,
      success: (res) => {
        ttsAudio = uni.createInnerAudioContext()
        ttsAudio.src = res.filename
        ttsAudio.play()
        ttsAudio.onEnded(() => { ttsAudio = null })
      }
    })
    // #endif
    
    // #ifndef MP-WEIXIN
    console.log('TTS Placeholder for:', text)
    // #endif
  }, 1000)
}

function confirmDelete(session) {
  uni.showModal({
    title: '确认删除',
    content: `确定要删除会话 "${session.title || '无标题对话'}" 吗？`,
    success: (res) => {
      if (res.confirm) {
        chatStore.deleteSession(session.id)
      }
    }
  })
}

async function createNewSession() {
  uni.vibrateShort()
  uni.showLoading({ title: '正在开启新对话...' })
  const baseUrl = chatStore.apiBaseUrl
  uni.request({
    url: `${baseUrl}/api/chat/sessions?user_id=${chatStore.userId}`,
    method: 'POST',
    success: (res) => {
      uni.hideLoading()
      if (res.statusCode === 200) {
        chatStore.fetchSessions() // 刷新列表
        chatStore.switchSession(res.data.id) // 切换到新会话
        closeSidebar()
        uni.showToast({ title: '新对话已开启', icon: 'none' })
      }
    },
    fail: () => {
      uni.hideLoading()
      uni.showToast({ title: '创建失败', icon: 'none' })
    }
  })
}

async function send() {
  if (!inputValue.value.trim()) return
  uni.vibrateShort()
  const text = inputValue.value
  inputValue.value = ''
  
  // 1. 添加用户消息
  chatStore.addMessage(true, text)
  scrollToBottom()
  
  // 2. 添加占位 AI 消息并清空快捷回复
  chatStore.quickReplies = []
  let aiPlaceholder = ''
  if (chatStore.isReasoning) aiPlaceholder = '正在深度思考中...'
  else if (chatStore.isDrawing) aiPlaceholder = '正在为您绘图...'
  
  chatStore.addMessage(false, aiPlaceholder)
  
  try {
    const baseUrl = chatStore.apiBaseUrl
    const sessionId = chatStore.currentSessionId || 'default'
    
    let fullContent = ''
    let sseBuffer = '' // SSE 数据缓冲区
    
    const requestTask = uni.request({
      url: `${baseUrl}/api/chat/sessions/${sessionId}/messages/stream`,
      method: 'POST',
      data: { 
        content: text,
        reasoning: chatStore.isReasoning,
        drawing: chatStore.isDrawing
      },
      enableChunked: true, // 开启分块传输
      header: {
        'Accept': 'text/event-stream'
      },
      success: (res) => {
        console.log('Stream finished')
        chatStore.isGenerating = false
        chatStore.currentRequestTask = null
      },
      fail: (err) => {
        console.error('Stream request failed:', err)
        chatStore.updateLastAiMessage('抱歉，连接服务器失败。')
        chatStore.isGenerating = false
        chatStore.currentRequestTask = null
      }
    })

    // 将任务引用存入 store 以便支持中止
    chatStore.currentRequestTask = requestTask
    chatStore.isGenerating = true

    // 监听分块数据 (SSE 格式)
    requestTask.onChunkReceived((res) => {
      // 处理二进制数据转字符串
      const chunkStr = new TextDecoder('utf-8').decode(res.data)
      sseBuffer += chunkStr
      
      const lines = sseBuffer.split('\n\n')
      // 最后一部分可能是不完整的，保留在缓冲区
      sseBuffer = lines.pop() || ''
      
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const dataStr = line.slice(6).trim()
          if (!dataStr) continue
          
          try {
            const data = JSON.parse(dataStr)
            if (data.type === 'start') {
              // 捕获危机检测状态
              chatStore.setRisk(data.risk_level, data.crisis_detected)
            } else if (data.type === 'content' && data.content) {
              fullContent += data.content
              chatStore.updateLastAiMessage(fullContent)
              scrollToBottom()
            } else if (data.type === 'done') {
              if (data.quick_replies) {
                chatStore.quickReplies = data.quick_replies
              }
              chatStore.isGenerating = false
              chatStore.currentRequestTask = null
            } else if (data.type === 'error') {
              chatStore.updateLastAiMessage('出错了：' + data.content)
              chatStore.isGenerating = false
            }
          } catch (e) {
            console.warn('Failed to parse SSE line:', line, e)
            // 如果解析失败，可能是数据还在缓冲区中未完全，暂时不处理
          }
        }
      }
    })
    
  } catch (e) {
    chatStore.updateLastAiMessage('网络连接异常')
    chatStore.isGenerating = false
  }
}

function callEmergency() {
  uni.makePhoneCall({
    phoneNumber: '120', // 默认紧急电话
    success: () => console.log('拨打成功'),
    fail: () => uni.showToast({ title: '拨打失败', icon: 'none' })
  })
}

// 记录是否处于自动滚动模式
let isAutoScrolling = true

function onScroll(e) {
  // 如果用户向上滚动超过一定距离，暂停自动滚动
  const { scrollTop: currentPos, scrollHeight, clientHeight } = e.detail
  const isAtBottom = scrollHeight - currentPos - clientHeight < 50
  isAutoScrolling = isAtBottom
}

function manualScrollToBottom() {
  isAutoScrolling = true
  scrollToBottom()
}

function scrollToBottom() {
  if (!isAutoScrolling) return
  
  nextTick(() => {
    // 优化滚动逻辑：使用更平滑的滚动，并减少不必要的计算
    // 第一次尝试直接跳到底部
    scrollTop.value = 999999
    
    // 50ms 后再次校准，防止动态内容导致的计算偏差
    setTimeout(() => {
      scrollTop.value = 1000000 + Math.random()
    }, 100)
  })
}
</script>

<style scoped>
.page-container {
  width: 100%;
  height: 100%;
  min-height: 100vh;
  overflow: hidden;
  position: relative;
  background: #fdfdfd;
}

.main-page {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #f8f8f8;
  position: relative;
  min-height: 0;
}

/* 危机预警提示栏 */
.crisis-banner {
  margin: 10px 16px;
  padding: 12px 16px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  gap: 10px;
  animation: slideDown 0.3s ease;
  z-index: 5;
}

@keyframes slideDown {
  from { opacity: 0; transform: translateY(-10px); }
  to { opacity: 1; transform: translateY(0); }
}

.crisis-banner.high {
  background: rgba(255, 59, 48, 0.1);
  border: 1px solid rgba(255, 59, 48, 0.2);
  color: #ff3b30;
}

.crisis-banner.moderate, .crisis-banner.low {
  background: rgba(255, 149, 0, 0.1);
  border: 1px solid rgba(255, 149, 0, 0.2);
  color: #ff9500;
}

.crisis-text {
  flex: 1;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.4;
}

.crisis-call {
  font-size: 13px;
  font-weight: 600;
  text-decoration: underline;
  flex-shrink: 0;
}

/* 回到最新消息按钮 */
.back-to-bottom {
  position: absolute;
  bottom: 180px;
  right: 16px;
  background: rgba(255, 255, 255, 0.9);
  padding: 6px 12px;
  border-radius: 20px;
  display: flex;
  align-items: center;
  gap: 4px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.08);
  border: 1px solid #e5e5ea;
  z-index: 99;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.back-bottom-text {
  font-size: 12px;
  color: #007aff;
  font-weight: 500;
}

/* 侧边栏样式 */
.sidebar-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  z-index: 2000;
  visibility: hidden;
  pointer-events: none;
  transition: visibility 0.3s;
}

.sidebar-overlay.open {
  visibility: visible;
  pointer-events: auto;
}

.sidebar-mask {
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  backdrop-filter: blur(2px);
  opacity: 0;
  transition: opacity 0.3s;
}

.sidebar-overlay.open .sidebar-mask {
  opacity: 1;
}

.sidebar-content {
  width: 280px;
  height: 100%;
  background: #fdfdfd;
  display: flex;
  flex-direction: column;
  position: relative;
  transform: translateX(-100%);
  transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1);
  box-shadow: 10px 0 30px rgba(0,0,0,0.1);
  z-index: 2001;
}

.sidebar-overlay.open .sidebar-content {
  transform: translateX(0);
}

.sidebar-header {
  padding: 16px;
  padding-top: 60px;
}

.search-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.search-box {
  flex: 1;
  background: #f2f2f7;
  border-radius: 12px;
  padding: 8px 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-input {
  flex: 1;
  font-size: 15px;
  background: transparent;
  border: none;
  color: #1a1a1b;
}

.new-chat-btn {
  width: 36px;
  height: 36px;
  background: #f2f2f7;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.new-chat-btn:active {
  transform: scale(0.9);
  background: #e5e5ea;
}

.sidebar-scroll {
  flex: 1;
  padding: 0 16px;
}

.menu-group {
  margin-bottom: 24px;
}

.menu-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 12px;
  border-radius: 12px;
  margin-bottom: 4px;
  transition: background-color 0.2s;
}

.menu-item:active {
  background-color: #f2f2f7;
}

.menu-item.active {
  background-color: #f2f2f7;
}

.menu-icon-box {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  flex-shrink: 0;
}

.ai-avatar-gradient {
  background: linear-gradient(135deg, #a5b4fc 0%, #818cf8 100%);
}

.menu-avatar {
  width: 100%;
  height: 100%;
}

.gray-border {
  border: 1px solid #e5e5ea;
}

.menu-label {
  font-size: 16px;
  color: #1a1a1b;
  font-weight: 500;
}

.history-section {
  margin-top: 10px;
}

.section-title {
  font-size: 13px;
  color: #8e8e93;
  margin-left: 12px;
  margin-bottom: 12px;
  display: block;
}

.history-item {
  padding: 12px 14px;
  border-radius: 12px;
  margin-bottom: 4px;
  transition: all 0.2s;
}

.history-item:active {
  background: #f2f2f7;
}

.history-item.selected {
  background: #f2f2f7;
}

.history-text {
  font-size: 15px;
  color: #1a1a1b;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-footer-btn-area {
  padding: 16px;
}

.back-pill-btn {
  background: #f2f2f7;
  border-radius: 20px;
  padding: 8px 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  width: fit-content;
  transition: all 0.2s;
}

.back-pill-btn:active {
  transform: scale(0.95);
  background: #e5e5ea;
}

.mini-pill-avatar {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  overflow: hidden;
}

.pill-avatar-img {
  width: 100%;
  height: 100%;
}

.pill-text {
  font-size: 14px;
  color: #1a1a1b;
  font-weight: 500;
}

.sidebar-user-footer {
  padding: 16px;
  border-top: 1px solid #f2f2f7;
}

.user-info-bar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.user-avatar-rect {
  width: 40px;
  height: 40px;
  border-radius: 10px;
  overflow: hidden;
}

.user-avatar-img {
  width: 100%;
  height: 100%;
}

.user-nickname {
  flex: 1;
  font-size: 15px;
  color: #1a1a1b;
  font-weight: 600;
}

.user-actions {
  display: flex;
  gap: 12px;
}

.action-icon-btn {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.action-icon-btn:active {
  transform: scale(0.9);
  opacity: 0.7;
}

.action-icon-img {
  width: 20px;
  height: 20px;
}

/* 聊天内容区 */
.chat-body {
  flex: 1;
  width: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* 强制显示并美化滚动条 */
.chat-body ::-webkit-scrollbar {
  width: 6px;
  display: block;
}

.chat-body ::-webkit-scrollbar-thumb {
  background-color: rgba(0, 0, 0, 0.2);
  border-radius: 10px;
}

.chat-body ::-webkit-scrollbar-track {
  background-color: transparent;
}

.message-list {
  padding: 16px 16px 32px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.chat-textarea-placeholder {
  color: #b0b0b5;
  font-size: 16px;
}

/* 顶部导航栏 */
.main-header {
  height: 44px;
  padding-top: var(--status-bar-height);
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding-left: 16px;
  padding-right: 16px;
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(15px);
  z-index: 100;
  flex-shrink: 0;
  box-sizing: content-box;
  border-bottom: 1px solid rgba(0, 0, 0, 0.05);
}

.header-left {
  width: 80px;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: flex-start;
}

.header-center {
  flex: 1;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-width: 0;
}

.header-title-box {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 4px;
}

.session-title-text {
  font-size: 16px;
  font-weight: 600;
  color: #1a1a1b;
  max-width: 120px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.header-desc {
  font-size: 11px;
  color: #8e8e93;
  margin-top: 2px;
}

.header-right {
  width: 80px;
  height: 100%;
  display: flex;
  flex-direction: row;
  justify-content: flex-end;
  align-items: center;
  gap: 12px;
}

.header-icon-btn {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  transition: background-color 0.2s;
}

.header-icon-btn:active {
  background-color: rgba(0, 0, 0, 0.05);
}


.icon-text {
  font-size: 14px;
  color: #1a1a1b;
  font-weight: 600;
}

.icon-text.on {
  color: #007aff;
}

.header-icon-img {
  width: 20px;
  height: 20px;
}

.camera-icon-img {
  width: 20px;
  height: 20px;
}

.plus-icon-img {
  width: 20px;
  height: 20px;
}

.chevron-text {
  font-size: 12px;
  color: #8e8e93;
  margin-left: 4px;
}

.footer-icon-text {
  font-size: 14px;
  color: #1a1a1b;
  font-weight: 700;
}

.send-arrow-text {
  font-size: 16px;
  color: #ffffff;
  font-weight: 900;
  line-height: 16px;
}

/* 底部输入栏 */
.main-footer {
  background: #ffffff;
  padding-bottom: env(safe-area-inset-bottom);
}

.input-row-container {
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 12px;
  padding: 8px 16px;
  width: 100%;
  box-sizing: border-box;
}

.camera-btn-box {
  width: 32px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.input-capsule-bg {
  flex: 1;
  min-width: 0;
  background: #f2f2f7;
  border-radius: 22px;
  padding: 0 8px 0 16px;
  display: flex;
  flex-direction: row;
  align-items: flex-end;
  min-height: 44px;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

.input-capsule-bg:focus-within {
  background: #ffffff;
  box-shadow: 0 0 0 1.5px #007aff, 0 4px 12px rgba(0, 122, 255, 0.1);
}

.chat-textarea {
  flex: 1;
  font-size: 16px;
  color: #1a1a1b;
  padding: 10px 0;
  margin: 0;
  min-height: 24px;
  max-height: 120px;
  line-height: 24px;
}

.plus-btn-circle {
  width: 32px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.plus-btn-circle:active {
  transform: scale(0.9);
}

.input-action-btn-box {
  width: 32px;
  min-width: 32px;
  height: 44px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.send-btn-wrapper {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
}

.send-btn-wrapper:active {
  transform: scale(0.9);
}

.send-btn-wrapper.disabled {
  opacity: 0.9;
}

.send-arrow-circle {
  width: 32px;
  height: 32px;
  background: #007aff;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(0, 122, 255, 0.3);
}

.send-arrow-circle.disabled {
  background: #c7c7cc;
  box-shadow: none;
}

.send-arrow-circle:active {
  background: #0062cc;
}

.stop-btn-circle {
  width: 32px;
  height: 32px;
  background: #1a1a1b;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stop-inner-square {
  width: 10px;
  height: 10px;
  background: #ffffff;
  border-radius: 2px;
}
</style>
