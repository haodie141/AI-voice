import React from 'react'
import { motion } from 'framer-motion'

const QuickReplies = ({ replies, onSelect }) => {
  if (!replies || replies.length === 0) return null
  
  return (
    <div className="px-4 py-3 border-t border-dark-border bg-dark-bg/50">
      <p className="text-xs text-dark-muted mb-2">快捷回复</p>
      <div className="flex flex-wrap gap-2">
        {replies.map((reply, index) => (
          <motion.button
            key={index}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: index * 0.1 }}
            onClick={() => onSelect(reply)}
            className={`
              px-4 py-2 rounded-full text-sm transition-all duration-200
              border border-dark-border hover:border-primary/50 hover:bg-dark-card
              ${reply.tag === 'crisis' 
                ? 'border-red-500/50 text-red-400 hover:border-red-500 hover:bg-red-500/10' 
                : 'text-dark-text'
              }
            `}
          >
            {reply.text}
          </motion.button>
        ))}
      </div>
    </div>
  )
}

export default QuickReplies
