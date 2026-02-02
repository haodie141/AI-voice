import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { 
  ArrowLeft, 
  Moon, 
  Sun, 
  Type, 
  Bell, 
  Shield, 
  Download,
  Trash2,
  Info,
  ChevronRight
} from 'lucide-react'
import useChatStore from '../store/chatStore'

const SettingsPage = () => {
  const navigate = useNavigate()
  const { sessions, clearAllSessions } = useChatStore()
  
  // 设置状态
  const [settings, setSettings] = useState(() => {
    const saved = localStorage.getItem('app-settings')
    return saved ? JSON.parse(saved) : {
      theme: 'dark',
      fontSize: 'medium',
      notifications: true,
      autoSave: true,
      soundEnabled: false
    }
  })
  
  // 保存设置到localStorage并应用
  useEffect(() => {
    localStorage.setItem('app-settings', JSON.stringify(settings))
    
    // 应用字体大小
    document.documentElement.style.fontSize = {
      small: '14px',
      medium: '16px',
      large: '18px'
    }[settings.fontSize]
    
    // 应用主题
    const root = document.documentElement
    if (settings.theme === 'light') {
      root.classList.add('light-theme')
      root.classList.remove('dark-theme')
    } else if (settings.theme === 'dark') {
      root.classList.remove('light-theme')
      root.classList.add('dark-theme')
    } else {
      // 跟随系统
      const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
      if (prefersDark) {
        root.classList.add('dark-theme')
        root.classList.remove('light-theme')
      } else {
        root.classList.add('light-theme')
        root.classList.remove('dark-theme')
      }
    }
  }, [settings])
  
  const updateSetting = (key, value) => {
    setSettings(prev => ({ ...prev, [key]: value }))
  }
  
  // 导出对话记录
  const handleExport = async () => {
    try {
      const exportData = {
        exportDate: new Date().toISOString(),
        sessions: sessions.map(s => ({
          id: s.id,
          title: s.title,
          createdAt: s.started_at
        }))
      }
      
      const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `心灯对话记录_${new Date().toLocaleDateString()}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch (error) {
      console.error('导出失败:', error)
    }
  }
  
  // 清除所有数据
  const handleClearData = () => {
    if (window.confirm('确定要清除所有对话记录吗？此操作不可恢复。')) {
      clearAllSessions?.()
      localStorage.removeItem('app-settings')
      navigate('/')
    }
  }
  
  return (
    <div className="min-h-screen bg-dark-bg text-dark-text">
      {/* 头部 */}
      <header className="sticky top-0 z-10 bg-dark-bg/95 backdrop-blur border-b border-dark-border">
        <div className="flex items-center gap-3 px-4 py-3">
          <button 
            onClick={() => navigate(-1)}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <h1 className="text-lg font-medium">设置</h1>
        </div>
      </header>
      
      <main className="px-4 py-4 space-y-6 max-w-lg mx-auto">
        {/* 外观设置 */}
        <section>
          <h2 className="text-sm font-medium text-dark-muted mb-3 px-1">外观</h2>
          <div className="bg-dark-card rounded-xl border border-dark-border divide-y divide-dark-border">
            {/* 主题 */}
            <div className="flex items-center justify-between p-4">
              <div className="flex items-center gap-3">
                {settings.theme === 'dark' ? (
                  <Moon className="w-5 h-5 text-primary" />
                ) : (
                  <Sun className="w-5 h-5 text-yellow-400" />
                )}
                <span>主题模式</span>
              </div>
              <select
                value={settings.theme}
                onChange={(e) => updateSetting('theme', e.target.value)}
                className="bg-dark-border text-dark-text px-3 py-1.5 rounded-lg text-sm"
              >
                <option value="dark">深色</option>
                <option value="light">浅色</option>
                <option value="system">跟随系统</option>
              </select>
            </div>
            
            {/* 字体大小 */}
            <div className="flex items-center justify-between p-4">
              <div className="flex items-center gap-3">
                <Type className="w-5 h-5 text-primary" />
                <span>字体大小</span>
              </div>
              <div className="flex gap-2">
                {['small', 'medium', 'large'].map((size) => (
                  <button
                    key={size}
                    onClick={() => updateSetting('fontSize', size)}
                    className={`px-3 py-1.5 rounded-lg text-sm transition-colors ${
                      settings.fontSize === size
                        ? 'bg-primary text-white'
                        : 'bg-dark-border text-dark-muted hover:text-dark-text'
                    }`}
                  >
                    {size === 'small' ? '小' : size === 'medium' ? '中' : '大'}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>
        
        {/* 通知设置 */}
        <section>
          <h2 className="text-sm font-medium text-dark-muted mb-3 px-1">通知</h2>
          <div className="bg-dark-card rounded-xl border border-dark-border divide-y divide-dark-border">
            <div className="flex items-center justify-between p-4">
              <div className="flex items-center gap-3">
                <Bell className="w-5 h-5 text-primary" />
                <div>
                  <span>推送通知</span>
                  <p className="text-xs text-dark-muted">接收关怀提醒</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.notifications}
                  onChange={(e) => updateSetting('notifications', e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-dark-border peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary"></div>
              </label>
            </div>
          </div>
        </section>
        
        {/* 数据管理 */}
        <section>
          <h2 className="text-sm font-medium text-dark-muted mb-3 px-1">数据管理</h2>
          <div className="bg-dark-card rounded-xl border border-dark-border divide-y divide-dark-border">
            <button 
              onClick={handleExport}
              className="flex items-center justify-between p-4 w-full hover:bg-dark-border/50 transition-colors"
            >
              <div className="flex items-center gap-3">
                <Download className="w-5 h-5 text-primary" />
                <div className="text-left">
                  <span>导出对话记录</span>
                  <p className="text-xs text-dark-muted">保存为JSON文件</p>
                </div>
              </div>
              <ChevronRight className="w-5 h-5 text-dark-muted" />
            </button>
            
            <button 
              onClick={handleClearData}
              className="flex items-center justify-between p-4 w-full hover:bg-dark-border/50 transition-colors"
            >
              <div className="flex items-center gap-3">
                <Trash2 className="w-5 h-5 text-red-400" />
                <div className="text-left">
                  <span className="text-red-400">清除所有数据</span>
                  <p className="text-xs text-dark-muted">删除所有对话记录</p>
                </div>
              </div>
              <ChevronRight className="w-5 h-5 text-dark-muted" />
            </button>
          </div>
        </section>
        
        {/* 隐私与安全 */}
        <section>
          <h2 className="text-sm font-medium text-dark-muted mb-3 px-1">隐私与安全</h2>
          <div className="bg-dark-card rounded-xl border border-dark-border divide-y divide-dark-border">
            <div className="flex items-center justify-between p-4">
              <div className="flex items-center gap-3">
                <Shield className="w-5 h-5 text-primary" />
                <div>
                  <span>自动保存对话</span>
                  <p className="text-xs text-dark-muted">对话内容会安全存储在本地</p>
                </div>
              </div>
              <label className="relative inline-flex items-center cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.autoSave}
                  onChange={(e) => updateSetting('autoSave', e.target.checked)}
                  className="sr-only peer"
                />
                <div className="w-11 h-6 bg-dark-border peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-primary"></div>
              </label>
            </div>
          </div>
        </section>
        
        {/* 关于 */}
        <section>
          <h2 className="text-sm font-medium text-dark-muted mb-3 px-1">关于</h2>
          <div className="bg-dark-card rounded-xl border border-dark-border p-4">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-purple-600 rounded-xl flex items-center justify-center">
                <span className="text-2xl">💡</span>
              </div>
              <div>
                <h3 className="font-medium">心灯 AI 心理助手</h3>
                <p className="text-xs text-dark-muted">版本 1.0.0</p>
              </div>
            </div>
            <p className="text-sm text-dark-muted leading-relaxed">
              心灯是一款AI驱动的心理健康对话助手，旨在提供温暖、安全的心理支持。
              我们采用先进的AI技术，结合专业的心理学知识，为您提供贴心的陪伴。
            </p>
            <div className="mt-3 pt-3 border-t border-dark-border">
              <p className="text-xs text-dark-muted flex items-center gap-1">
                <Info className="w-3 h-3" />
                本应用仅供参考，不能替代专业医疗建议
              </p>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}

export default SettingsPage
