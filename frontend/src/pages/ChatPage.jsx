import React, { useEffect, useRef, useState, useCallback } from 'react'
import { useNavigate, useParams, useLocation } from 'react-router-dom'
import { ArrowLeft, MoreVertical, Send, Mic, MicOff, Plus, AlertTriangle, LogIn, X, Phone } from 'lucide-react'
import useChatStore from '../store/chatStore'
import MessageBubble from '../components/MessageBubble'
import QuickReplies from '../components/QuickReplies'
import TypingIndicator from '../components/TypingIndicator'
import CrisisAlert from '../components/CrisisAlert'
import AIVoiceCall from '../components/AIVoiceCall'

const ChatPage = () => {
  const navigate = useNavigate()
  const { sessionId } = useParams()
  const location = useLocation()
  const messagesEndRef = useRef(null)
  const inputRef = useRef(null)
  const timerRef = useRef(null)
  const initialMessageSentRef = useRef(false)  // 防止重复发送初始消息
  const recognitionRef = useRef(null)
  
  const [inputValue, setInputValue] = useState('')
  const [showCrisisAlert, setShowCrisisAlert] = useState(false)
  const [timerDisplay, setTimerDisplay] = useState(0)
  const [isRecording, setIsRecording] = useState(false)
  const [speechSupported, setSpeechSupported] = useState(false)
  
  const {
    messages,
    quickReplies,
    isLoading,
    isTyping,
    timerActive,
    timerSeconds,
    timeoutCount,
    crisisInfo,
    currentSessionId,
    sendMessage,
    sendQuickReply,
    triggerTimeout,
    setTyping,
    loadSessionHistory,
    createSession,
    initUser,
    isGuest,
    guestRoundCount,
    showLoginPrompt,
    isVoiceCallActive,
    voiceCallStatus,
    setVoiceCallActive,
    setVoiceCallStatus
  } = useChatStore()
  
  // 初始化
  useEffect(() => {
    // 重置标记（新的会话）
    initialMessageSentRef.current = false
    
    const init = async () => {
      await initUser()
      
      if (sessionId) {
        await loadSessionHistory(sessionId)
        return  // 已有会话，不发送初始消息
      }
      
      if (!currentSessionId) {
        await createSession()
      }
      
      // 处理初始消息（从首页带过来的）- 防止重复发送
      const initialMsg = location.state?.initialMessage
      const autoStartVoice = location.state?.autoStartVoice
      
      if ((initialMsg || autoStartVoice) && !initialMessageSentRef.current) {
        initialMessageSentRef.current = true  // 标记已发送
        // 清除state防止重复发送
        navigate(location.pathname, { replace: true, state: {} })
        
        // 延迟发送确保会话已创建
        setTimeout(() => {
          if (initialMsg) {
            sendMessage(initialMsg)
          }
          if (autoStartVoice) {
            setVoiceCallActive(true)
          }
        }, 300)
      }
    }
    
    init()
    
    // 清理函数
    return () => {
      initialMessageSentRef.current = false
    }
  }, [sessionId])
  
  // 滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])
  
  // 定时器逻辑
  useEffect(() => {
    if (timerActive && !isTyping && !isLoading && messages.length > 0) {
      setTimerDisplay(timerSeconds)
      
      timerRef.current = setInterval(() => {
        setTimerDisplay(prev => {
          if (prev <= 1) {
            clearInterval(timerRef.current)
            triggerTimeout()
            return 0
          }
          return prev - 1
        })
      }, 1000)
    } else {
      clearInterval(timerRef.current)
      setTimerDisplay(0)
    }
    
    return () => clearInterval(timerRef.current)
  }, [timerActive, isTyping, isLoading, timerSeconds, messages.length])
  
  // 显示危机警报
  useEffect(() => {
    if (crisisInfo) {
      setShowCrisisAlert(true)
    }
  }, [crisisInfo])
  
  // 初始化语音识别
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (SpeechRecognition) {
      setSpeechSupported(true)
      const recognition = new SpeechRecognition()
      recognition.continuous = false
      recognition.interimResults = true
      recognition.lang = 'zh-CN'
      
      recognition.onresult = (event) => {
        const transcript = Array.from(event.results)
          .map(result => result[0].transcript)
          .join('')
        setInputValue(transcript)
      }
      
      recognition.onerror = (event) => {
        console.error('语音识别错误:', event.error)
        setIsRecording(false)
      }
      
      recognition.onend = () => {
        setIsRecording(false)
      }
      
      recognitionRef.current = recognition
    }
    
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort()
      }
    }
  }, [])
  
  // 切换语音输入
  const toggleVoiceInput = useCallback(() => {
    if (!speechSupported) {
      alert('您的浏览器不支持语音输入功能')
      return
    }
    
    if (isRecording) {
      recognitionRef.current?.stop()
      setIsRecording(false)
    } else {
      recognitionRef.current?.start()
      setIsRecording(true)
    }
  }, [speechSupported, isRecording])
  
  // 处理输入变化
  const handleInputChange = useCallback((e) => {
    const value = e.target.value
    setInputValue(value)
    
    if (value.length > 0 && !isTyping) {
      setTyping(true)
    } else if (value.length === 0 && isTyping) {
      setTyping(false)
    }
  }, [isTyping, setTyping])
  
  // 处理发送
  const handleSend = useCallback(async () => {
    if (!inputValue.trim() || isLoading) return
    
    const message = inputValue.trim()
    setInputValue('')
    setTyping(false)
    await sendMessage(message)
  }, [inputValue, isLoading, sendMessage, setTyping])
  
  // 处理按键
  const handleKeyPress = useCallback((e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }, [handleSend])
  
  // 处理快捷回复
  const handleQuickReply = useCallback(async (reply) => {
    setTyping(false)
    await sendQuickReply(reply)
  }, [sendQuickReply, setTyping])
  
  return (
    <div className="h-full flex flex-col bg-dark-bg">
      {/* 危机警报 */}
      {showCrisisAlert && crisisInfo && (
        <CrisisAlert 
          info={crisisInfo} 
          onClose={() => setShowCrisisAlert(false)} 
        />
      )}
      
      {/* 登录提示弹窗 */}
      {showLoginPrompt && (
        <div className="fixed inset-0 bg-black/60 z-50 flex items-center justify-center p-4">
          <div className="bg-dark-card border border-dark-border rounded-2xl p-6 max-w-sm w-full animate-fadeIn">
            <div className="text-center mb-4">
              <div className="w-16 h-16 bg-primary/20 rounded-full flex items-center justify-center mx-auto mb-4">
                <LogIn className="w-8 h-8 text-primary" />
              </div>
              <h3 className="text-lg font-medium mb-2">游客体验已结束</h3>
              <p className="text-dark-muted text-sm">
                您已使用完10轮免费对话。登录或注册后可享受无限对话，并保存您的对话历史。
              </p>
            </div>
            <div className="space-y-3">
              <button
                onClick={() => {
                  useChatStore.setState({ showLoginPrompt: false })
                  navigate('/login')
                }}
                className="w-full py-3 bg-primary text-white rounded-xl font-medium hover:bg-primary-dark transition-colors"
              >
                登录 / 注册
              </button>
              <button
                onClick={() => useChatStore.setState({ showLoginPrompt: false })}
                className="w-full py-3 bg-dark-border text-dark-text rounded-xl font-medium hover:bg-dark-card transition-colors"
              >
                稍后再说
              </button>
            </div>
          </div>
        </div>
      )}
      
      {/* 头部 */}
      <header className="flex items-center justify-between px-4 py-3 border-b border-dark-border bg-dark-bg/95 backdrop-blur-sm">
        <button 
          onClick={() => navigate('/')}
          className="p-2 hover:bg-dark-card rounded-lg transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
            <span className="text-sm">💡</span>
          </div>
          <div>
            <span className="font-medium">心灯</span>
            {isGuest && (
              <div className="text-xs text-dark-muted">
                游客模式 · 剩余{10 - guestRoundCount}轮
              </div>
            )}
          </div>
        </div>
        
        <div className="flex items-center gap-2">
          <button 
            onClick={() => setVoiceCallActive(true)}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors text-primary"
            title="开始语音通话"
          >
            <Phone className="w-5 h-5" />
          </button>
          <button className="p-2 hover:bg-dark-card rounded-lg transition-colors">
            <MoreVertical className="w-5 h-5" />
          </button>
        </div>
      </header>
      
      {/* 语音通话界面 */}
      {isVoiceCallActive && (
        <AIVoiceCall 
          onEndCall={async () => {
            setVoiceCallActive(false)
            if (currentSessionId) {
              await loadSessionHistory(currentSessionId)
            }
          }}
        />
      )}
      
      {/* 定时器显示 */}
      {timerActive && timerDisplay > 0 && !isTyping && (
        <div className="px-4 py-2 bg-dark-card/50 border-b border-dark-border">
          <div className="flex items-center justify-between text-xs">
            <span className="text-dark-muted">
              {timeoutCount > 0 ? `第${timeoutCount + 1}次等待中...` : '等待回复中...'}
            </span>
            <span className={`font-mono ${timerDisplay <= 10 ? 'text-orange-400' : 'text-dark-muted'}`}>
              {timerDisplay}s
            </span>
          </div>
          <div className="mt-1 h-1 bg-dark-border rounded-full overflow-hidden">
            <div 
              className="h-full bg-primary transition-all duration-1000 ease-linear"
              style={{ width: `${(timerDisplay / timerSeconds) * 100}%` }}
            />
          </div>
        </div>
      )}
      
      {/* 消息区域 */}
      <main className="flex-1 overflow-y-auto px-4 py-4">
        {messages.length === 0 && !isLoading && (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <div className="w-16 h-16 bg-gradient-to-br from-blue-500/20 to-purple-600/20 rounded-full flex items-center justify-center mb-4">
              <span className="text-3xl">💡</span>
            </div>
            <h2 className="text-lg font-medium mb-2">开始新的对话</h2>
            <p className="text-dark-muted text-sm max-w-xs">
              我会用温暖的方式陪伴你，帮助你探索内心的感受
            </p>
          </div>
        )}
        
        {messages.map((message, index) => (
          <MessageBubble 
            key={message.id || index}
            message={message}
            isLast={index === messages.length - 1}
          />
        ))}
        
        {/* 只有在没有流式消息时才显示typing indicator */}
        {isLoading && !messages.some(m => m.isStreaming) && <TypingIndicator />}
        
        <div ref={messagesEndRef} />
      </main>
      
      {/* 快捷回复 */}
      {quickReplies.length > 0 && !isLoading && (
        <QuickReplies 
          replies={quickReplies}
          onSelect={handleQuickReply}
        />
      )}
      
      {/* 输入区域 */}
      <footer className="border-t border-dark-border bg-dark-bg safe-bottom">
        <div className="px-4 py-3">
          <div className="flex items-end gap-2">
            <button className="p-2 hover:bg-dark-card rounded-lg transition-colors flex-shrink-0">
              <Plus className="w-5 h-5 text-dark-muted" />
            </button>
            
            <div className="flex-1 bg-dark-card border border-dark-border rounded-2xl px-4 py-2 flex items-end gap-2">
              <textarea
                ref={inputRef}
                value={inputValue}
                onChange={handleInputChange}
                onKeyPress={handleKeyPress}
                placeholder="说说你的感受..."
                className="flex-1 bg-transparent text-dark-text placeholder-dark-muted resize-none max-h-32 text-sm leading-6"
                rows={1}
                style={{
                  height: 'auto',
                  minHeight: '24px'
                }}
                onInput={(e) => {
                  e.target.style.height = 'auto'
                  e.target.style.height = Math.min(e.target.scrollHeight, 128) + 'px'
                }}
              />
            </div>
            
            <button 
              onClick={toggleVoiceInput}
              className={`p-2 rounded-lg transition-colors flex-shrink-0 ${
                isRecording 
                  ? 'bg-red-500 text-white animate-pulse' 
                  : 'hover:bg-dark-card'
              }`}
              title={speechSupported ? (isRecording ? '停止录音' : '语音输入') : '不支持语音输入'}
            >
              {isRecording ? (
                <MicOff className="w-5 h-5" />
              ) : (
                <Mic className="w-5 h-5 text-dark-muted" />
              )}
            </button>
            
            <button 
              onClick={handleSend}
              disabled={!inputValue.trim() || isLoading}
              className={`p-2 rounded-lg transition-colors flex-shrink-0 ${
                inputValue.trim() && !isLoading
                  ? 'bg-primary text-white hover:bg-primary-dark'
                  : 'bg-dark-card text-dark-muted'
              }`}
            >
              <Send className="w-5 h-5" />
            </button>
          </div>
          
          <p className="text-center text-xs text-dark-muted mt-2">
            内容由 AI 生成，不能替代专业医生建议
          </p>
        </div>
      </footer>
    </div>
  )
}

export default ChatPage
