import { reactive } from 'vue'

export const chatStore = reactive({
  userId: 'guest',
  currentSessionId: 'default',
  sessions: [],
  apiBaseUrl: 'http://10.51.129.26:8001',
  wsBaseUrl: 'ws://10.51.129.26:8001',
  isVoiceCallActive: false,
  voiceCallStatus: 'idle',
  activeGenerationId: null,
  lastAudioSeq: 0,
  ignoreAudioUntil: 0,
  transcript: '',
  aiText: '',
  error: null,
  isGenerating: false,
  isReasoning: false,
  isDrawing: false,
  isMuted: false,
  riskLevel: 'none',
  crisisDetected: false,
  currentRequestTask: null,
  quickReplies: [],
  messages: [
    { isUser: false, content: '你好！我是你的 AI 医疗健康助手。我可以为你提供健康咨询、疾病预警和生活建议。请问有什么可以帮你的吗？' }
  ],
  setRisk(level, detected) {
    this.riskLevel = level || 'none'
    this.crisisDetected = !!detected
  },
  resetRisk() {
    this.riskLevel = 'none'
    this.crisisDetected = false
  },
  setReasoning(v) {
    this.isReasoning = v
    if (v) this.isDrawing = false // 互斥
  },
  setDrawing(v) {
    this.isDrawing = v
    if (v) this.isReasoning = false // 互斥
  },
  setMuted(v) {
    this.isMuted = v
  },
  setVoiceCallActive(v) {
    this.isVoiceCallActive = v
  },
  setVoiceCallStatus(v) {
    this.voiceCallStatus = v
    if (v === 'thinking' || v === 'speaking') {
      this.isGenerating = true
    } else if (v === 'listening' || v === 'idle') {
      this.isGenerating = false
    }
  },
  setActiveGenerationId(id) {
    this.activeGenerationId = id
    this.lastAudioSeq = 0
  },
  setIgnoreAudioUntil(ts) {
    this.ignoreAudioUntil = ts
  },
  updateLastAudioSeq(seq) {
    this.lastAudioSeq = Math.max(this.lastAudioSeq || 0, seq || 0)
  },
  appendAiText(delta) {
    this.aiText += delta || ''
  },
  resetAiText() {
    this.aiText = ''
  },
  resetVoiceBuffers() {
    this.activeGenerationId = null
    this.lastAudioSeq = 0
    this.ignoreAudioUntil = Date.now() + 500
    this.isGenerating = false
  },
  setTranscript(t) {
    this.transcript = t || ''
  },
  setError(e) {
    this.error = e
    this.isGenerating = false
  },
  addMessage(isUser, content) {
    // 避免添加完全重复的连续消息
    if (this.messages.length > 0) {
      const last = this.messages[this.messages.length - 1]
      if (last.isUser === isUser && last.content === content && content !== '...') return
    }
    this.messages.push({ isUser, content })
  },
  updateLastUserMessage(content) {
    if (this.messages.length > 0 && this.messages[this.messages.length - 1].isUser) {
      this.messages[this.messages.length - 1].content = content
    } else {
      this.addMessage(true, content)
    }
  },
  updateLastAiMessage(content) {
    if (this.messages.length > 0 && !this.messages[this.messages.length - 1].isUser) {
      this.messages[this.messages.length - 1].content = content
    } else {
      this.addMessage(false, content)
    }
  },
  stopGeneration() {
    if (this.currentRequestTask) {
      this.currentRequestTask.abort()
      this.currentRequestTask = null
    }
    this.isGenerating = false
    // 如果最后一条消息是空或占位，可以移除或标记
    if (this.messages.length > 0) {
      const lastMsg = this.messages[this.messages.length - 1]
      if (!lastMsg.isUser && (lastMsg.content === '' || lastMsg.content === '...')) {
        lastMsg.content = '（已中止）'
      }
    }
  },
  async fetchSessions() {
    try {
      const baseUrl = this.apiBaseUrl
      uni.request({
        url: `${baseUrl}/api/chat/sessions?user_id=${this.userId}`,
        method: 'GET',
        success: (res) => {
          if (res.statusCode === 200) {
            this.sessions = res.data
          }
        }
      })
    } catch (e) {
      console.error('获取会话列表失败', e)
    }
  },
  switchSession(sessionId) {
    this.currentSessionId = sessionId
    // 切换会话时重置消息列表 (实际应用中应从后端加载历史记录)
    this.messages = [
      { isUser: false, content: '正在加载会话内容...' }
    ]
    this.loadHistory(sessionId)
  },
  async deleteSession(sessionId) {
    try {
      const baseUrl = this.apiBaseUrl
      uni.request({
        url: `${baseUrl}/api/chat/sessions/${sessionId}`,
        method: 'DELETE',
        success: (res) => {
          if (res.statusCode === 200) {
            this.fetchSessions()
            if (this.currentSessionId === sessionId) {
              this.currentSessionId = 'default'
              this.messages = [{ isUser: false, content: '会话已删除，已为您切回默认会话。' }]
            }
          }
        }
      })
    } catch (e) {
      console.error('删除会话失败', e)
    }
  },
  async loadHistory(sessionId) {
    try {
      const baseUrl = this.apiBaseUrl
      uni.request({
        url: `${baseUrl}/api/chat/sessions/${sessionId}`,
        method: 'GET',
        success: (res) => {
          if (res.statusCode === 200) {
            this.messages = res.data.messages.map(m => ({
              isUser: m.role === 'user',
              content: m.content
            }))
            if (this.messages.length === 0) {
              this.messages.push({ isUser: false, content: '你好！这里是新会话。' })
            }
          }
        }
      })
    } catch (e) {
      console.error('加载历史失败', e)
    }
  }
})
