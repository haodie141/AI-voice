import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import api from '../services/api'

const MAX_GUEST_ROUNDS = 10  // 游客最多对话轮数

const useChatStore = create(
  persist(
    (set, get) => ({
      // 用户信息
      userId: null,
      isGuest: true,  // 是否是游客模式
      guestRoundCount: 0,  // 游客对话轮数
      
      // 会话列表
      sessions: [],
      currentSessionId: null,
      
      // 消息
      messages: [],
      
      // 快捷回复
      quickReplies: [],
      
      // 定时器状态
      timerSeconds: 60,
      timerActive: false,
      timeoutCount: 0,
      
      // 输入状态
      isTyping: false,
      isLoading: false,
      
      // 危机信息
      crisisInfo: null,
      
      // 失败消息（用于重试）
      lastFailedMessage: null,
      
      // 显示登录提示
      showLoginPrompt: false,
      isVoiceCallActive: false,
      voiceCallStatus: 'idle', // 'listening', 'thinking', 'speaking', 'idle'
      
      // 设置用户ID
      setUserId: (userId) => {
        set({ userId, isGuest: false, guestRoundCount: 0 })
      },

      // 语音通话控制
      setVoiceCallActive: (active) => set({ isVoiceCallActive: active }),
      setVoiceCallStatus: (status) => set({ voiceCallStatus: status }),
      
      // 初始化用户（游客模式不创建用户）
      initUser: async () => {
        const state = get()
        
        // 如果已经是明确的游客模式（无userId），直接返回
        if (state.isGuest && !state.userId) {
          return null
        }
        
        // 检查localStorage中是否有已登录用户
        const savedUser = localStorage.getItem('user')
        if (savedUser) {
          const user = JSON.parse(savedUser)
          if (!user.is_guest) {
            set({ userId: user.id, isGuest: false })
            return user.id
          }
        }
        
        // 如果已有userId且不是游客，验证是否有效
        if (state.userId && !state.isGuest) {
          try {
            await api.get(`/api/chat/users/${state.userId}`)
            return state.userId
          } catch {
            // 用户不存在，切换到游客模式
            set({ userId: null, isGuest: true, sessions: [] })
          }
        }
        
        // 默认进入游客模式（不立即创建用户，等发送消息时再创建）
        set({ isGuest: true })
        return null
      },
      
      // 检查是否可以继续对话（游客模式限制）
      canContinueChat: () => {
        const state = get()
        if (!state.isGuest) return true
        return state.guestRoundCount < MAX_GUEST_ROUNDS
      },
      
      // 获取剩余对话轮数
      getRemainingRounds: () => {
        const state = get()
        if (!state.isGuest) return Infinity
        return MAX_GUEST_ROUNDS - state.guestRoundCount
      },
      
      // 创建新会话
      createSession: async () => {
        let state = get()
        
        // 如果没有用户ID，先初始化
        if (!state.userId) {
          await state.initUser()
          state = get()  // 重新获取状态
        }
        
        // 游客模式使用临时会话ID
        if (!state.userId || state.isGuest) {
          const tempSessionId = `guest-${Date.now()}`
          set({
            currentSessionId: tempSessionId,
            messages: [],
            quickReplies: [],
            timerActive: false,
            timeoutCount: 0
          })
          return tempSessionId
        }
        
        try {
          const response = await api.post(`/api/chat/sessions?user_id=${state.userId}`, {
            title: '新对话'
          })
          const newSession = response.data
          set(state => ({
            sessions: [newSession, ...state.sessions],
            currentSessionId: newSession.id,
            messages: [],
            quickReplies: [],
            timerActive: false,
            timeoutCount: 0
          }))
          return newSession.id
        } catch (error) {
          console.error('创建会话失败:', error)
          // 失败时使用临时会话
          const tempSessionId = `guest-${Date.now()}`
          set({
            currentSessionId: tempSessionId,
            messages: [],
            quickReplies: [],
            timerActive: false,
            timeoutCount: 0,
            isGuest: true
          })
          return tempSessionId
        }
      },
      
      // 加载会话列表
      loadSessions: async () => {
        const state = get()
        // 游客模式不加载历史会话
        if (state.isGuest) {
          set({ sessions: [] })
          return
        }
        
        // 无用户时不加载
        if (!state.userId) {
          set({ sessions: [] })
          return
        }
        
        try {
          const response = await api.get(`/api/chat/sessions?user_id=${state.userId}`)
          set({ sessions: response.data })
        } catch (error) {
          // 静默处理错误，不影响使用
          set({ sessions: [] })
        }
      },
      
      // 加载会话历史
      loadSessionHistory: async (sessionId) => {
        const state = get()
        // 游客模式不加载历史
        if (state.isGuest) {
          set({ currentSessionId: sessionId, messages: [] })
          return
        }
        
        try {
          const response = await api.get(`/api/chat/sessions/${sessionId}`)
          set({
            currentSessionId: sessionId,
            messages: response.data.messages || []
          })
        } catch (error) {
          // 加载失败时清空消息，不阻止使用
          set({ currentSessionId: sessionId, messages: [] })
        }
      },
      
      // 删除会话
      deleteSession: async (sessionId) => {
        try {
          await api.delete(`/api/chat/sessions/${sessionId}`)
          set(state => ({
            sessions: state.sessions.filter(s => s.id !== sessionId),
            // 如果删除的是当前会话，清除当前状态
            ...(state.currentSessionId === sessionId ? {
              currentSessionId: null,
              messages: [],
              quickReplies: []
            } : {})
          }))
        } catch (error) {
          console.error('删除会话失败:', error)
        }
      },
      
      // 发送消息（流式）
      sendMessage: async (content) => {
        let state = get()
        
        // 检查游客对话限制
        if (state.isGuest && state.guestRoundCount >= 10) {
          set({ showLoginPrompt: true })
          return
        }
        
        let sessionId = state.currentSessionId
        
        // 游客模式：需要临时创建用户和会话来调用API
        if (state.isGuest && (!sessionId || sessionId.startsWith('guest-'))) {
          try {
            // 创建临时用户
            const userRes = await api.post('/api/chat/users', { nickname: null })
            const tempUserId = userRes.data.id
            
            // 创建临时会话
            const sessionRes = await api.post(`/api/chat/sessions?user_id=${tempUserId}`, {
              title: '游客对话'
            })
            sessionId = sessionRes.data.id
            set({ currentSessionId: sessionId })
          } catch (error) {
            console.error('创建临时会话失败:', error)
            set({ isLoading: false })
            return
          }
        } else if (!sessionId) {
          // 已登录用户：创建正常会话
          sessionId = await state.createSession()
          if (!sessionId) return
        }
        
        // 停止定时器
        set({ timerActive: false, isLoading: true })
        
        // 添加用户消息到本地
        const userMessage = {
          id: `temp-${Date.now()}`,
          role: 'user',
          content,
          created_at: new Date().toISOString()
        }
        set(state => ({
          messages: [...state.messages, userMessage]
        }))
        
        // 创建AI消息占位
        const aiMessageId = `ai-${Date.now()}`
        set(state => ({
          messages: [...state.messages, {
            id: aiMessageId,
            role: 'assistant',
            content: '',
            created_at: new Date().toISOString(),
            isStreaming: true
          }]
        }))
        
        try {
          // 使用流式API
          const response = await fetch(`/api/chat/sessions/${sessionId}/messages/stream`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify({ content, is_quick_reply: false })
          })
          
          const reader = response.body.getReader()
          const decoder = new TextDecoder()
          let buffer = ''
          
          while (true) {
            const { done, value } = await reader.read()
            if (done) break
            
            buffer += decoder.decode(value, { stream: true })
            const lines = buffer.split('\n\n')
            buffer = lines.pop() || ''
            
            for (const line of lines) {
              if (line.startsWith('data: ')) {
                try {
                  const data = JSON.parse(line.slice(6))
                  
                  if (data.type === 'content') {
                    // 更新AI消息内容
                    set(state => ({
                      messages: state.messages.map(msg =>
                        msg.id === aiMessageId
                          ? { ...msg, content: msg.content + data.content }
                          : msg
                      )
                    }))
                  } else if (data.type === 'done') {
                    // 完成，更新最终状态
                    const currentState = get()
                    set(state => ({
                      messages: state.messages.map(msg =>
                        msg.id === aiMessageId
                          ? { ...msg, id: data.message_id || aiMessageId, isStreaming: false }
                          : msg
                      ),
                      quickReplies: data.quick_replies || [],
                      timerSeconds: data.timer_seconds || 60,
                      timerActive: !currentState.isGuest,  // 游客模式不启动定时器
                      timeoutCount: 0,
                      crisisInfo: data.crisis_info,
                      isLoading: false,
                      // 游客模式增加对话轮数
                      guestRoundCount: currentState.isGuest ? currentState.guestRoundCount + 1 : 0
                    }))
                  } else if (data.type === 'error') {
                    console.error('流式响应错误:', data.content)
                    set({ isLoading: false })
                  }
                } catch (e) {
                  console.error('解析流数据失败:', e)
                }
              }
            }
          }
          
          // 更新会话标题
          if (state.messages.length <= 2) {
            set(state => ({
              sessions: state.sessions.map(s =>
                s.id === sessionId
                  ? { ...s, title: content.slice(0, 30) + (content.length > 30 ? '...' : '') }
                  : s
              )
            }))
          }
        } catch (error) {
          console.error('发送消息失败:', error)
          
          // 显示错误消息而不是删除
          set(state => ({
            messages: state.messages.map(msg =>
              msg.id === aiMessageId
                ? { 
                    ...msg, 
                    content: '⚠️ 网络连接出现问题，请稍后重试。\n\n如果问题持续，请检查网络连接或刷新页面。',
                    isStreaming: false,
                    isError: true
                  }
                : msg
            ),
            isLoading: false,
            // 添加重试功能
            lastFailedMessage: content
          }))
        }
      },
      
      // 重试发送失败的消息
      retryLastMessage: async () => {
        const state = get()
        if (state.lastFailedMessage) {
          // 移除错误消息
          set(state => ({
            messages: state.messages.filter(msg => !msg.isError),
            lastFailedMessage: null
          }))
          // 重新发送
          await get().sendMessage(state.lastFailedMessage)
        }
      },
      
      // 发送快捷回复
      sendQuickReply: async (quickReply) => {
        await get().sendMessage(quickReply.text)
      },
      
      // 触发超时
      triggerTimeout: async () => {
        const state = get()
        if (!state.currentSessionId || !state.timerActive || state.isTyping) return
        
        const newTimeoutCount = state.timeoutCount + 1
        set({ isLoading: true })
        
        try {
          const response = await api.post(`/api/chat/sessions/${state.currentSessionId}/timeout`, {
            session_id: state.currentSessionId,
            timeout_count: newTimeoutCount
          })
          
          const aiResponse = response.data
          
          set(state => ({
            messages: [...state.messages, aiResponse.message],
            quickReplies: aiResponse.quick_replies || [],
            timerSeconds: aiResponse.timer_seconds || 90,
            timeoutCount: newTimeoutCount,
            timerActive: true,
            crisisInfo: aiResponse.crisis_info,
            isLoading: false
          }))
        } catch (error) {
          console.error('超时处理失败:', error)
          set({ isLoading: false })
        }
      },
      
      // 更新输入状态
      setTyping: async (typing) => {
        const state = get()
        set({ isTyping: typing })
        
        if (typing && state.timerActive) {
          set({ timerActive: false })
        }
        
        // 通知后端
        if (state.currentSessionId) {
          try {
            await api.post(`/api/chat/sessions/${state.currentSessionId}/typing`, {
              is_typing: typing
            })
          } catch (error) {
            // 静默失败
          }
        }
      },
      
      // 重置定时器
      resetTimer: () => {
        set({
          timerActive: true,
          timerSeconds: 60,
          timeoutCount: 0
        })
      },
      
      // 停止定时器
      stopTimer: () => {
        set({ timerActive: false })
      },
      
      // 清除当前会话
      clearCurrentSession: () => {
        set({
          currentSessionId: null,
          messages: [],
          quickReplies: [],
          timerActive: false,
          timeoutCount: 0,
          crisisInfo: null
        })
      },
      
      // 清除所有会话
      clearAllSessions: () => {
        set({
          sessions: [],
          currentSessionId: null,
          messages: [],
          quickReplies: [],
          timerActive: false,
          timeoutCount: 0,
          crisisInfo: null
        })
      }
    }),
    {
      name: 'xindeng-chat-storage',
      partialize: (state) => ({
        userId: state.userId,
        // 游客模式不保存会话列表
        sessions: state.isGuest ? [] : state.sessions,
        isGuest: state.isGuest,
        guestRoundCount: state.guestRoundCount
      }),
      // 恢复状态时，游客模式清空会话
      onRehydrateStorage: () => (state) => {
        if (state?.isGuest) {
          state.sessions = []
          state.currentSessionId = null
          state.messages = []
        }
      }
    }
  )
)

export default useChatStore
