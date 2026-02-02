import React from 'react'
import { format } from 'date-fns'
import { Clock, AlertTriangle } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import userAvatar from '../img/狸花猫.png'
import aiAvatar from '../img/波斯猫.png'

const MessageBubble = ({ message, isLast }) => {
  const isUser = message.role === 'user'
  const isTimeout = message.is_timeout_message
  const isStreaming = message.isStreaming
  
  // 格式化时间
  const formatTime = (dateStr) => {
    try {
      return format(new Date(dateStr), 'HH:mm')
    } catch {
      return ''
    }
  }
  
  // 处理消息内容（简单的markdown样式）
  const formatContent = (content) => {
    if (!content) return ''
    
    // 处理emoji和表情符号
    let formatted = content
    
    // 处理加粗
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    
    // 处理列表
    formatted = formatted.replace(/^- (.+)$/gm, '• $1')
    
    // 处理换行
    formatted = formatted.split('\n').map((line, i) => (
      <span key={i}>
        {line.includes('<strong>') ? (
          <span dangerouslySetInnerHTML={{ __html: line }} />
        ) : (
          line
        )}
        {i < formatted.split('\n').length - 1 && <br />}
      </span>
    ))
    
    return formatted
  }
  
  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4 animate-fadeIn`}>
      {/* AI头像 */}
      {!isUser && (
        <div className="flex-shrink-0 mr-2">
          <img 
            src={aiAvatar} 
            alt="AI" 
            className="w-8 h-8 rounded-full object-cover"
          />
        </div>
      )}
      
      <div className={`flex flex-col ${isUser ? 'items-end' : 'items-start'} max-w-[85%]`}>
        {/* 超时标记 */}
        {isTimeout && (
          <div className="flex items-center gap-1 text-xs text-orange-400 mb-1">
            <Clock className="w-3 h-3" />
            <span>主动关怀</span>
          </div>
        )}
        
        {/* 消息气泡 */}
        <div className={`
          px-4 py-3 rounded-2xl text-sm leading-relaxed
          ${isUser 
            ? 'bg-primary text-white rounded-tr-sm' 
            : 'bg-dark-card text-dark-text rounded-tl-sm border border-dark-border'
          }
        `}>
          {isUser ? (
            // 用户消息直接显示
            message.content
          ) : isStreaming && !message.content ? (
            // 等待AI响应时显示"正在思考中..."
            <div className="flex items-center gap-2 text-dark-muted">
              <span>正在思考中</span>
              <span className="flex gap-1">
                <span className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{animationDelay: '0ms'}}></span>
                <span className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{animationDelay: '150ms'}}></span>
                <span className="w-1.5 h-1.5 bg-primary rounded-full animate-bounce" style={{animationDelay: '300ms'}}></span>
              </span>
            </div>
          ) : (
            // AI消息使用Markdown渲染
            <div className="markdown-content">
              <ReactMarkdown 
                remarkPlugins={[remarkGfm]}
                components={{
                  // 自定义渲染组件
                  p: ({children}) => <p className="mb-2 last:mb-0">{children}</p>,
                  ul: ({children}) => <ul className="list-disc list-inside mb-2 space-y-1">{children}</ul>,
                  ol: ({children}) => <ol className="list-decimal list-inside mb-2 space-y-1">{children}</ol>,
                  li: ({children}) => <li className="ml-2">{children}</li>,
                  strong: ({children}) => <strong className="font-semibold text-primary-light">{children}</strong>,
                  em: ({children}) => <em className="italic">{children}</em>,
                  blockquote: ({children}) => (
                    <blockquote className="border-l-2 border-primary/50 pl-3 my-2 italic text-dark-muted">
                      {children}
                    </blockquote>
                  ),
                  code: ({inline, children}) => 
                    inline ? (
                      <code className="bg-dark-border px-1 rounded text-xs">{children}</code>
                    ) : (
                      <pre className="bg-dark-border p-2 rounded my-2 overflow-x-auto text-xs">
                        <code>{children}</code>
                      </pre>
                    ),
                  a: ({href, children}) => (
                    <a href={href} className="text-primary underline" target="_blank" rel="noopener noreferrer">
                      {children}
                    </a>
                  ),
                }}
              >
                {message.content || ''}
              </ReactMarkdown>
              {/* 流式输出时在末尾显示... */}
              {isStreaming && message.content && (
                <span className="text-primary animate-pulse">...</span>
              )}
            </div>
          )}
        </div>
        
        {/* 时间戳 */}
        <span className="text-xs text-dark-muted mt-1">
          {formatTime(message.created_at)}
        </span>
        
        {/* 危机警告标记 */}
        {message.metadata?.risk_level && message.metadata.risk_level !== 'none' && (
          <div className={`
            flex items-center gap-1 text-xs mt-1
            ${message.metadata.risk_level === 'high' ? 'text-red-400' : 'text-orange-400'}
          `}>
            <AlertTriangle className="w-3 h-3" />
            <span>
              {message.metadata.risk_level === 'high' ? '已识别危机信号' : '需要关注'}
            </span>
          </div>
        )}
      </div>
      
      {/* 用户头像 */}
      {isUser && (
        <div className="flex-shrink-0 ml-2">
          <img 
            src={userAvatar} 
            alt="用户" 
            className="w-8 h-8 rounded-full object-cover"
          />
        </div>
      )}
    </div>
  )
}

export default MessageBubble
