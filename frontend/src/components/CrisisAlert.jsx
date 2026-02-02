import React from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { AlertTriangle, Phone, X, Heart } from 'lucide-react'

const CrisisAlert = ({ info, onClose }) => {
  if (!info) return null
  
  return (
    <AnimatePresence>
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -20 }}
        className="fixed top-0 left-0 right-0 z-50 p-4"
      >
        <div className="bg-gradient-to-r from-red-900/90 to-orange-900/90 backdrop-blur-sm rounded-2xl border border-red-500/30 p-4 shadow-xl">
          <div className="flex items-start gap-3">
            <div className="flex-shrink-0 w-10 h-10 bg-red-500/20 rounded-full flex items-center justify-center">
              <Heart className="w-5 h-5 text-red-400" />
            </div>
            
            <div className="flex-1">
              <div className="flex items-center justify-between mb-2">
                <h3 className="font-semibold text-white flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-orange-400" />
                  我们很关心你
                </h3>
                <button 
                  onClick={onClose}
                  className="p-1 hover:bg-white/10 rounded-full transition-colors"
                >
                  <X className="w-4 h-4 text-white/70" />
                </button>
              </div>
              
              <p className="text-white/80 text-sm mb-3">
                如果你正在经历困难时刻，请记住你并不孤单。
                专业的帮助随时为你准备。
              </p>
              
              <div className="bg-black/20 rounded-xl p-3">
                <p className="text-xs text-white/60 mb-1">{info.name}</p>
                <a 
                  href={`tel:${info.number}`}
                  className="flex items-center gap-2 text-white font-medium"
                >
                  <Phone className="w-4 h-4" />
                  <span>{info.number}</span>
                </a>
                <p className="text-xs text-white/60 mt-1">{info.description}</p>
              </div>
              
              <div className="flex gap-2 mt-3">
                <a 
                  href={`tel:${info.number}`}
                  className="flex-1 flex items-center justify-center gap-2 px-4 py-2 bg-red-500 hover:bg-red-600 text-white rounded-xl transition-colors text-sm font-medium"
                >
                  <Phone className="w-4 h-4" />
                  立即拨打
                </a>
                <button
                  onClick={onClose}
                  className="px-4 py-2 bg-white/10 hover:bg-white/20 text-white rounded-xl transition-colors text-sm"
                >
                  我知道了
                </button>
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </AnimatePresence>
  )
}

export default CrisisAlert
