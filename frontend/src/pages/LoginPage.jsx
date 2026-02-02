import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { User, Lock, Mail, Eye, EyeOff } from 'lucide-react'
import useChatStore from '../store/chatStore'
import api from '../services/api'

const LoginPage = () => {
  const navigate = useNavigate()
  const { setUserId } = useChatStore()
  
  const [isLogin, setIsLogin] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  
  const [formData, setFormData] = useState({
    nickname: '',
    email: '',
    password: ''
  })
  
  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value
    })
    setError('')
  }
  
  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    
    try {
      if (isLogin) {
        // 登录
        const response = await api.post('/api/chat/users/login', {
          email: formData.email,
          password: formData.password
        })
        const user = response.data
        setUserId(user.id)
        localStorage.setItem('user', JSON.stringify(user))
        navigate('/')
      } else {
        // 注册
        const response = await api.post('/api/chat/users/register', {
          nickname: formData.nickname,
          email: formData.email,
          password: formData.password
        })
        const user = response.data
        setUserId(user.id)
        localStorage.setItem('user', JSON.stringify(user))
        navigate('/')
      }
    } catch (err) {
      setError(err.response?.data?.detail || '操作失败，请重试')
    } finally {
      setLoading(false)
    }
  }
  
  // 游客体验（不创建用户，直接进入游客模式）
  const handleGuestLogin = () => {
    // 清除任何已有的用户数据
    localStorage.removeItem('user')
    // 设置为游客模式
    useChatStore.setState({ 
      userId: null, 
      isGuest: true, 
      guestRoundCount: 0,
      sessions: [],
      messages: [],
      currentSessionId: null
    })
    navigate('/')
  }
  
  return (
    <div className="min-h-screen bg-dark-bg flex flex-col items-center justify-center p-4">
      {/* Logo */}
      <div className="mb-8 text-center">
        <div className="w-20 h-20 bg-gradient-to-br from-blue-500 to-purple-600 rounded-full flex items-center justify-center mx-auto mb-4">
          <span className="text-4xl">💡</span>
        </div>
        <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
          心灯
        </h1>
        <p className="text-dark-muted text-sm mt-2">
          AI 心理健康助手
        </p>
      </div>
      
      {/* 表单 */}
      <div className="w-full max-w-sm">
        <div className="bg-dark-card border border-dark-border rounded-2xl p-6">
          {/* 切换标签 */}
          <div className="flex mb-6 bg-dark-border rounded-lg p-1">
            <button
              onClick={() => setIsLogin(true)}
              className={`flex-1 py-2 rounded-md text-sm font-medium transition-colors ${
                isLogin ? 'bg-primary text-white' : 'text-dark-muted'
              }`}
            >
              登录
            </button>
            <button
              onClick={() => setIsLogin(false)}
              className={`flex-1 py-2 rounded-md text-sm font-medium transition-colors ${
                !isLogin ? 'bg-primary text-white' : 'text-dark-muted'
              }`}
            >
              注册
            </button>
          </div>
          
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* 昵称（仅注册） */}
            {!isLogin && (
              <div className="relative">
                <User className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-dark-muted" />
                <input
                  type="text"
                  name="nickname"
                  value={formData.nickname}
                  onChange={handleChange}
                  placeholder="昵称"
                  className="w-full bg-dark-border text-dark-text rounded-xl py-3 pl-11 pr-4 text-sm placeholder-dark-muted focus:ring-2 focus:ring-primary/50"
                  required={!isLogin}
                />
              </div>
            )}
            
            {/* 邮箱 */}
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-dark-muted" />
              <input
                type="email"
                name="email"
                value={formData.email}
                onChange={handleChange}
                placeholder="邮箱"
                className="w-full bg-dark-border text-dark-text rounded-xl py-3 pl-11 pr-4 text-sm placeholder-dark-muted focus:ring-2 focus:ring-primary/50"
                required
              />
            </div>
            
            {/* 密码 */}
            <div className="relative">
              <Lock className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-dark-muted" />
              <input
                type={showPassword ? 'text' : 'password'}
                name="password"
                value={formData.password}
                onChange={handleChange}
                placeholder="密码"
                className="w-full bg-dark-border text-dark-text rounded-xl py-3 pl-11 pr-11 text-sm placeholder-dark-muted focus:ring-2 focus:ring-primary/50"
                required
                minLength={6}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2"
              >
                {showPassword ? (
                  <EyeOff className="w-5 h-5 text-dark-muted" />
                ) : (
                  <Eye className="w-5 h-5 text-dark-muted" />
                )}
              </button>
            </div>
            
            {/* 错误提示 */}
            {error && (
              <p className="text-red-400 text-sm text-center">{error}</p>
            )}
            
            {/* 提交按钮 */}
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-primary text-white rounded-xl font-medium hover:bg-primary-dark transition-colors disabled:opacity-50"
            >
              {loading ? '处理中...' : (isLogin ? '登录' : '注册')}
            </button>
          </form>
          
          {/* 分割线 */}
          <div className="flex items-center my-6">
            <div className="flex-1 h-px bg-dark-border"></div>
            <span className="px-4 text-dark-muted text-sm">或</span>
            <div className="flex-1 h-px bg-dark-border"></div>
          </div>
          
          {/* 游客登录 */}
          <button
            onClick={handleGuestLogin}
            disabled={loading}
            className="w-full py-3 bg-dark-border text-dark-text rounded-xl font-medium hover:bg-dark-card transition-colors disabled:opacity-50"
          >
            游客体验
          </button>
        </div>
        
        {/* 隐私提示 */}
        <p className="text-center text-xs text-dark-muted mt-6">
          登录即表示您同意我们的服务条款和隐私政策
        </p>
      </div>
    </div>
  )
}

export default LoginPage
