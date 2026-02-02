import React, { useEffect } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import HomePage from './pages/HomePage'
import ChatPage from './pages/ChatPage'
import SettingsPage from './pages/SettingsPage'
import PHQ9Page from './pages/PHQ9Page'
import LoginPage from './pages/LoginPage'

function App() {
  // 应用启动时加载保存的主题设置
  useEffect(() => {
    const savedSettings = localStorage.getItem('app-settings')
    if (savedSettings) {
      const settings = JSON.parse(savedSettings)
      const root = document.documentElement
      
      // 应用字体大小
      root.style.fontSize = {
        small: '14px',
        medium: '16px',
        large: '18px'
      }[settings.fontSize] || '16px'
      
      // 应用主题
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
    }
  }, [])
  
  return (
    <BrowserRouter>
      <div className="h-full bg-dark-bg text-dark-text">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:sessionId" element={<ChatPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/assessment/phq9" element={<PHQ9Page />} />
        </Routes>
      </div>
    </BrowserRouter>
  )
}

export default App
