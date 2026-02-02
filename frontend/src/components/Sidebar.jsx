import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { X, Plus, MessageCircle, Settings, HelpCircle, Moon, Trash2, ClipboardList, User, LogOut } from 'lucide-react'
import useChatStore from '../store/chatStore'
import { format } from 'date-fns'
import { zhCN } from 'date-fns/locale'

const Sidebar = ({ isOpen, onClose }) => {
  const navigate = useNavigate()
  const { sessions, createSession, clearCurrentSession, loadSessionHistory, deleteSession, userId, isGuest, guestRoundCount } = useChatStore()
  const [user, setUser] = useState(null)
  
  useEffect(() => {
    const savedUser = localStorage.getItem('user')
    if (savedUser) {
      setUser(JSON.parse(savedUser))
    }
  }, [userId])
  
  const handleLogout = () => {
    localStorage.removeItem('user')
    setUser(null)
    useChatStore.setState({ userId: null, sessions: [], messages: [] })
    navigate('/login')
    onClose()
  }
  
  const handleNewChat = async () => {
    clearCurrentSession()
    await createSession()
    onClose()
    navigate('/chat')
  }
  
  const handleSelectSession = async (sessionId) => {
    await loadSessionHistory(sessionId)
    onClose()
    navigate(`/chat/${sessionId}`)
  }
  
  const handleDeleteSession = async (e, sessionId) => {
    e.stopPropagation() // 阻止触发选择事件
    if (window.confirm('确定要删除这个对话吗？')) {
      await deleteSession(sessionId)
    }
  }
  
  // 游客模式不显示会话列表
  const displaySessions = isGuest ? [] : sessions
  
  // 按日期分组会话
  const groupedSessions = displaySessions.reduce((groups, session) => {
    const date = new Date(session.started_at)
    const today = new Date()
    const yesterday = new Date(today)
    yesterday.setDate(yesterday.getDate() - 1)
    
    let label = ''
    if (date.toDateString() === today.toDateString()) {
      label = '今天'
    } else if (date.toDateString() === yesterday.toDateString()) {
      label = '昨天'
    } else {
      label = format(date, 'M月d日', { locale: zhCN })
    }
    
    if (!groups[label]) {
      groups[label] = []
    }
    groups[label].push(session)
    return groups
  }, {})
  
  return (
    <>
      {/* 遮罩层 */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-black/50 z-40 transition-opacity"
          onClick={onClose}
        />
      )}
      
      {/* 侧边栏 */}
      <div className={`
        fixed top-0 left-0 h-full w-72 bg-dark-bg border-r border-dark-border z-50
        transform transition-transform duration-300 ease-out
        ${isOpen ? 'translate-x-0' : '-translate-x-full'}
        flex flex-col min-h-0
      `}>
        {/* 头部 */}
        <div className="flex items-center justify-between px-4 py-4 border-b border-dark-border">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center">
              <span className="text-sm">💡</span>
            </div>
            <span className="font-semibold">心灯 AI</span>
          </div>
          <button 
            onClick={onClose}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        
        {/* 新对话按钮 */}
        <div className="px-4 py-3">
          <button
            onClick={handleNewChat}
            className="w-full flex items-center justify-center gap-2 px-4 py-3 bg-primary hover:bg-primary-dark text-white rounded-xl transition-colors"
          >
            <Plus className="w-5 h-5" />
            <span>新对话</span>
          </button>
        </div>
        
        {/* 会话列表 */}
        <div className="flex-1 min-h-0 overflow-y-auto px-2">
          {Object.entries(groupedSessions).map(([label, sessionList]) => (
            <div key={label} className="mb-4">
              <div className="px-2 py-2 text-xs text-dark-muted font-medium">
                {label}
              </div>
              {sessionList.map((session) => (
                <div
                  key={session.id}
                  onClick={() => handleSelectSession(session.id)}
                  className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg hover:bg-dark-card transition-colors text-left group cursor-pointer"
                >
                  <MessageCircle className="w-4 h-4 text-dark-muted flex-shrink-0" />
                  <span className="text-sm text-dark-text truncate flex-1">
                    {session.title || '新对话'}
                  </span>
                  <button
                    onClick={(e) => handleDeleteSession(e, session.id)}
                    className="p-1 hover:bg-red-500/20 rounded opacity-0 group-hover:opacity-100 transition-all"
                    title="删除对话"
                  >
                    <Trash2 className="w-4 h-4 text-red-400" />
                  </button>
                </div>
              ))}
            </div>
          ))}
          
          {displaySessions.length === 0 && (
            <div className="px-4 py-8 text-center text-dark-muted text-sm">
              {isGuest ? (
                <div>
                  <p className="mb-2">游客模式</p>
                  <p className="text-xs">对话不会保存，剩余{10 - guestRoundCount}轮</p>
                  <button
                    onClick={() => { onClose(); navigate('/login') }}
                    className="mt-3 text-primary text-xs hover:underline"
                  >
                    登录后保存历史记录
                  </button>
                </div>
              ) : (
                '暂无对话记录'
              )}
            </div>
          )}
        </div>
        
        {/* 底部菜单 */}
        <div className="border-t border-dark-border">
          {/* 用户信息 */}
          <div className="px-4 py-3 border-b border-dark-border">
            {user && !user.is_guest ? (
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 bg-primary/20 rounded-full flex items-center justify-center">
                    <User className="w-4 h-4 text-primary" />
                  </div>
                  <div>
                    <div className="text-sm font-medium">{user.nickname}</div>
                    <div className="text-xs text-dark-muted">{user.email}</div>
                  </div>
                </div>
                <button
                  onClick={handleLogout}
                  className="p-2 hover:bg-dark-card rounded-lg transition-colors"
                  title="退出登录"
                >
                  <LogOut className="w-4 h-4 text-dark-muted" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => { onClose(); navigate('/login') }}
                className="w-full flex items-center justify-center gap-2 py-2 bg-primary/10 text-primary rounded-lg hover:bg-primary/20 transition-colors"
              >
                <User className="w-4 h-4" />
                <span className="text-sm">登录 / 注册</span>
              </button>
            )}
          </div>
          
          <button 
            onClick={() => { onClose(); navigate('/assessment/phq9') }}
            className="w-full flex items-center gap-3 px-4 py-3 hover:bg-dark-card transition-colors"
          >
            <ClipboardList className="w-5 h-5 text-primary" />
            <span className="text-sm">心理评估</span>
            <span className="ml-auto text-xs text-dark-muted">PHQ-9</span>
          </button>
          <button 
            onClick={() => { onClose(); navigate('/settings') }}
            className="w-full flex items-center gap-3 px-4 py-3 hover:bg-dark-card transition-colors"
          >
            <Settings className="w-5 h-5 text-dark-muted" />
            <span className="text-sm">设置</span>
          </button>
          <button className="w-full flex items-center gap-3 px-4 py-3 hover:bg-dark-card transition-colors">
            <HelpCircle className="w-5 h-5 text-dark-muted" />
            <span className="text-sm">帮助与反馈</span>
          </button>
        </div>
      </div>
    </>
  )
}

export default Sidebar
