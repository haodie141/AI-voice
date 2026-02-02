import React, { useEffect, useState, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { Menu, Volume2, VolumeX, Plus, MessageCircle, Heart, Brain, Sparkles, Send, Mic, Phone } from 'lucide-react'
import useChatStore from '../store/chatStore'
import Sidebar from '../components/Sidebar'

const HomePage = () => {
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [soundEnabled, setSoundEnabled] = useState(true)
  const [inputValue, setInputValue] = useState('')
  const inputRef = useRef(null)
  
  const { initUser, createSession, sessions, loadSessions, userId, sendMessage, isGuest } = useChatStore()
  
  // 处理发送消息
  const handleSendMessage = async () => {
    if (!inputValue.trim()) return
    
    const message = inputValue.trim()
    setInputValue('')
    
    // 创建会话并发送消息
    const sessionId = await createSession()
    if (sessionId) {
      navigate('/chat', { state: { initialMessage: message } })
    }
  }
  
  // 处理按键
  const handleKeyPress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSendMessage()
    }
  }
  
  useEffect(() => {
    initUser().then(() => {
      // 只有非游客才加载会话
      const state = useChatStore.getState()
      if (!state.isGuest) {
        loadSessions()
      }
    })
  }, [])
  
  const handleNewChat = async () => {
    const sessionId = await createSession()
    if (sessionId) {
      navigate('/chat')
    }
  }

  const handleVoiceCall = async () => {
    const sessionId = await createSession()
    if (sessionId) {
      navigate('/chat', { state: { autoStartVoice: true } })
    }
  }
  
  const quickStarters = [
    {
      icon: '💭',
      text: '我最近心情不太好，想聊聊',
      tag: 'mood'
    },
    {
      icon: '😴',
      text: '我最近总是睡不好觉',
      tag: 'sleep'
    },
    {
      icon: '😰',
      text: '我感觉压力很大',
      tag: 'stress'
    }
  ]
  
  const features = [
    { icon: Heart, text: '深度研究', color: 'text-pink-400', prompt: '我想深入了解一下自己的心理状态' },
    { icon: Brain, text: '心理辅导', color: 'text-blue-400', prompt: '我需要一些心理辅导和建议' },
    { icon: MessageCircle, text: '倾诉陪伴', color: 'text-green-400', prompt: '我只是想找人聊聊天，倾诉一下' },
    { icon: Sparkles, text: '放松练习', color: 'text-purple-400', prompt: '我想做一些放松练习，帮我舒缓压力' }
  ]
  
  // 功能按钮点击处理
  const handleFeatureClick = async (feature) => {
    const sessionId = await createSession()
    if (sessionId) {
      navigate('/chat', { state: { initialMessage: feature.prompt } })
    }
  }
  
  return (
    <div className="h-full flex flex-col bg-dark-bg">
      {/* 侧边栏 */}
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      
      {/* 头部 */}
      <header className="flex items-center justify-between px-4 py-3 border-b border-dark-border">
        <button 
          onClick={() => setSidebarOpen(true)}
          className="p-2 hover:bg-dark-card rounded-lg transition-colors"
        >
          <Menu className="w-6 h-6" />
        </button>
        
        <div className="flex items-center gap-2">
          <button 
            onClick={handleVoiceCall}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors text-primary"
            title="语音通话"
          >
            <Phone className="w-5 h-5" />
          </button>
          <button 
            onClick={() => setSoundEnabled(!soundEnabled)}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors"
          >
            {soundEnabled ? <Volume2 className="w-5 h-5" /> : <VolumeX className="w-5 h-5" />}
          </button>
          <button 
            onClick={handleNewChat}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors"
          >
            <Plus className="w-5 h-5" />
          </button>
        </div>
      </header>
      
      {/* 主内容区 */}
      <main className="flex-1 overflow-y-auto px-4 py-6">
        {/* Logo和欢迎语 */}
        <div className="flex items-center gap-3 mb-4">
          <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
            <span className="text-2xl">💡</span>
          </div>
          <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
            心灯
          </h1>
        </div>
        
        <p className="text-dark-text mb-2">
          你好，我是心灯 AI 助手
        </p>
        <p className="text-dark-muted text-sm mb-8">
          我会用温暖的方式陪伴你，帮助你探索内心。
          无论何时，我都在这里倾听。
        </p>
        
        {/* 快速开始 */}
        <div className="space-y-3 mb-8">
          {quickStarters.map((starter, index) => (
            <button
              key={index}
              onClick={async () => {
                const sessionId = await createSession()
                if (sessionId) {
                  navigate('/chat', { state: { initialMessage: starter.text } })
                }
              }}
              className="w-full flex items-center gap-3 px-4 py-3 bg-dark-card border border-dark-border rounded-xl hover:border-primary/50 transition-all text-left group"
            >
              <span className="text-xl">{starter.icon}</span>
              <span className="text-dark-text group-hover:text-white transition-colors">
                {starter.text}
              </span>
            </button>
          ))}
        </div>
        
        {/* 最近对话 */}
        {sessions.length > 0 && (
          <div className="mb-8">
            <h2 className="text-sm text-dark-muted mb-3">最近对话</h2>
            <div className="space-y-2">
              {sessions.slice(0, 3).map((session) => (
                <button
                  key={session.id}
                  onClick={() => navigate(`/chat/${session.id}`)}
                  className="w-full flex items-center gap-3 px-4 py-3 bg-dark-card/50 border border-dark-border/50 rounded-xl hover:bg-dark-card transition-all text-left"
                >
                  <MessageCircle className="w-4 h-4 text-dark-muted" />
                  <span className="text-dark-text text-sm truncate">
                    {session.title || '新对话'}
                  </span>
                </button>
              ))}
            </div>
          </div>
        )}
      </main>
      
      {/* 底部功能栏 */}
      <footer className="border-t border-dark-border safe-bottom">
        {/* 功能快捷入口 */}
        <div className="flex justify-around py-3 px-4 border-b border-dark-border">
          {features.map((feature, index) => (
            <button
              key={index}
              onClick={() => handleFeatureClick(feature)}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-dark-border hover:bg-dark-card hover:border-primary/50 transition-colors"
            >
              <feature.icon className={`w-4 h-4 ${feature.color}`} />
              <span className="text-xs text-dark-text">{feature.text}</span>
            </button>
          ))}
        </div>
        
        {/* 输入框 */}
        <div className="px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex-1 bg-dark-card border border-dark-border rounded-2xl px-4 py-2.5 flex items-center gap-2">
              <input
                ref={inputRef}
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder="有什么想和我聊聊的..."
                className="flex-1 bg-transparent text-dark-text placeholder-dark-muted text-sm outline-none"
              />
              <button className="p-1.5 hover:bg-dark-border rounded-full transition-colors">
                <Mic className="w-5 h-5 text-dark-muted" />
              </button>
            </div>
            <button 
              onClick={handleSendMessage}
              disabled={!inputValue.trim()}
              className={`p-3 rounded-full transition-colors ${
                inputValue.trim()
                  ? 'bg-primary text-white hover:bg-primary-dark'
                  : 'bg-dark-card text-dark-muted border border-dark-border'
              }`}
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
          <p className="text-center text-xs text-dark-muted mt-2">
            内容由 AI 生成，仅供参考
          </p>
        </div>
      </footer>
    </div>
  )
}

export default HomePage
