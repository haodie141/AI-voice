import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ChevronRight, ChevronLeft, AlertCircle, CheckCircle } from 'lucide-react'

// PHQ-9 问题
const PHQ9_QUESTIONS = [
  "做事时提不起劲或没有兴趣",
  "感到心情低落、沮丧或绝望",
  "入睡困难、睡不安稳或睡眠过多",
  "感到疲倦或没有活力",
  "食欲不振或吃太多",
  "觉得自己很糟糕——或觉得自己很失败，或让自己或家人失望",
  "注意力难以集中，例如阅读报纸或看电视时",
  "动作或说话速度慢得让别人注意到？或正好相反——烦躁或坐立不安，比平常动来动去更多",
  "有不如死掉或用某种方式伤害自己的念头"
]

// 选项
const OPTIONS = [
  { value: 0, label: "完全没有", description: "过去两周内从未出现" },
  { value: 1, label: "有几天", description: "少于一周的时间" },
  { value: 2, label: "一半以上的天数", description: "超过一周的时间" },
  { value: 3, label: "几乎每天", description: "几乎每一天都有" }
]

// 结果解读
const getResult = (score) => {
  if (score <= 4) {
    return {
      level: "minimal",
      title: "极轻微",
      color: "text-green-400",
      bgColor: "bg-green-500/20",
      description: "您目前的情绪状态良好，没有明显的抑郁症状。继续保持健康的生活方式！",
      suggestion: "建议保持规律作息、适当运动、与亲友保持联系。"
    }
  } else if (score <= 9) {
    return {
      level: "mild",
      title: "轻度",
      color: "text-yellow-400",
      bgColor: "bg-yellow-500/20",
      description: "您可能正在经历一些轻微的情绪困扰，这是很常见的。",
      suggestion: "建议关注自我情绪变化，尝试一些放松技巧，如深呼吸、冥想等。如持续两周以上，建议咨询专业人士。"
    }
  } else if (score <= 14) {
    return {
      level: "moderate",
      title: "中度",
      color: "text-orange-400",
      bgColor: "bg-orange-500/20",
      description: "您目前可能正在经历中度的情绪困扰，这可能会影响您的日常生活。",
      suggestion: "建议寻求专业心理咨询或医生的帮助。同时可以尝试与信任的人倾诉您的感受。"
    }
  } else if (score <= 19) {
    return {
      level: "moderate-severe",
      title: "中重度",
      color: "text-red-400",
      bgColor: "bg-red-500/20",
      description: "您目前可能正在经历较严重的情绪困扰，这需要得到关注和帮助。",
      suggestion: "强烈建议尽快寻求专业心理医生或精神科医生的帮助。请不要独自承受这些感受。"
    }
  } else {
    return {
      level: "severe",
      title: "重度",
      color: "text-red-500",
      bgColor: "bg-red-500/30",
      description: "您目前可能正在经历严重的情绪困扰，请务必寻求专业帮助。",
      suggestion: "请立即联系专业心理医生或前往医院精神科就诊。如有自伤念头，请拨打心理危机热线：010-82951332（24小时）"
    }
  }
}

const PHQ9Page = () => {
  const navigate = useNavigate()
  const [currentQuestion, setCurrentQuestion] = useState(0)
  const [answers, setAnswers] = useState(Array(9).fill(null))
  const [showResult, setShowResult] = useState(false)
  
  const handleAnswer = (value) => {
    const newAnswers = [...answers]
    newAnswers[currentQuestion] = value
    setAnswers(newAnswers)
  }
  
  const handleNext = () => {
    if (currentQuestion < 8) {
      setCurrentQuestion(currentQuestion + 1)
    } else {
      setShowResult(true)
    }
  }
  
  const handlePrev = () => {
    if (currentQuestion > 0) {
      setCurrentQuestion(currentQuestion - 1)
    }
  }
  
  const totalScore = answers.reduce((sum, val) => sum + (val || 0), 0)
  const result = getResult(totalScore)
  const progress = ((currentQuestion + 1) / 9) * 100
  
  // 结果页面
  if (showResult) {
    return (
      <div className="min-h-screen bg-dark-bg text-dark-text">
        <header className="sticky top-0 z-10 bg-dark-bg/95 backdrop-blur border-b border-dark-border">
          <div className="flex items-center gap-3 px-4 py-3">
            <button 
              onClick={() => navigate('/')}
              className="p-2 hover:bg-dark-card rounded-lg transition-colors"
            >
              <ArrowLeft className="w-5 h-5" />
            </button>
            <h1 className="text-lg font-medium">评估结果</h1>
          </div>
        </header>
        
        <main className="px-4 py-6 max-w-lg mx-auto">
          {/* 分数展示 */}
          <div className={`${result.bgColor} rounded-2xl p-6 text-center mb-6`}>
            <div className="text-5xl font-bold mb-2">{totalScore}</div>
            <div className={`text-xl font-medium ${result.color}`}>{result.title}</div>
            <div className="text-sm text-dark-muted mt-1">满分27分</div>
          </div>
          
          {/* 结果解读 */}
          <div className="bg-dark-card rounded-xl border border-dark-border p-4 mb-6">
            <h3 className="font-medium mb-3 flex items-center gap-2">
              {result.level === 'minimal' || result.level === 'mild' ? (
                <CheckCircle className="w-5 h-5 text-green-400" />
              ) : (
                <AlertCircle className="w-5 h-5 text-orange-400" />
              )}
              评估解读
            </h3>
            <p className="text-sm text-dark-muted leading-relaxed mb-4">
              {result.description}
            </p>
            <div className="bg-dark-border/50 rounded-lg p-3">
              <p className="text-sm leading-relaxed">
                <strong className="text-primary-light">建议：</strong>
                {result.suggestion}
              </p>
            </div>
          </div>
          
          {/* 详细得分 */}
          <div className="bg-dark-card rounded-xl border border-dark-border p-4 mb-6">
            <h3 className="font-medium mb-3">各题得分</h3>
            <div className="space-y-2">
              {PHQ9_QUESTIONS.map((q, i) => (
                <div key={i} className="flex items-center justify-between text-sm">
                  <span className="text-dark-muted truncate flex-1 mr-2">
                    {i + 1}. {q.slice(0, 20)}...
                  </span>
                  <span className={`font-medium ${answers[i] >= 2 ? 'text-orange-400' : 'text-dark-text'}`}>
                    {answers[i]}分
                  </span>
                </div>
              ))}
            </div>
          </div>
          
          {/* 紧急资源 */}
          {(result.level === 'moderate-severe' || result.level === 'severe') && (
            <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 mb-6">
              <h3 className="font-medium text-red-400 mb-2">紧急支持资源</h3>
              <div className="space-y-2 text-sm">
                <p>📞 北京心理危机热线：010-82951332（24小时）</p>
                <p>📞 全国心理援助热线：400-161-9995</p>
                <p>📞 生命热线：400-821-1215</p>
              </div>
            </div>
          )}
          
          {/* 操作按钮 */}
          <div className="space-y-3">
            <button
              onClick={() => navigate('/chat', { state: { initialMessage: '我刚做完PHQ-9评估，想聊聊我的感受' } })}
              className="w-full py-3 bg-primary text-white rounded-xl font-medium hover:bg-primary-dark transition-colors"
            >
              和心灯聊聊
            </button>
            <button
              onClick={() => {
                setShowResult(false)
                setCurrentQuestion(0)
                setAnswers(Array(9).fill(null))
              }}
              className="w-full py-3 bg-dark-card border border-dark-border text-dark-text rounded-xl font-medium hover:bg-dark-border transition-colors"
            >
              重新评估
            </button>
          </div>
          
          {/* 免责声明 */}
          <p className="text-xs text-dark-muted text-center mt-6">
            ⚠️ 本评估仅供参考，不能作为临床诊断依据。如有需要，请咨询专业医生。
          </p>
        </main>
      </div>
    )
  }
  
  // 问题页面
  return (
    <div className="min-h-screen bg-dark-bg text-dark-text flex flex-col">
      <header className="sticky top-0 z-10 bg-dark-bg/95 backdrop-blur border-b border-dark-border">
        <div className="flex items-center gap-3 px-4 py-3">
          <button 
            onClick={() => navigate(-1)}
            className="p-2 hover:bg-dark-card rounded-lg transition-colors"
          >
            <ArrowLeft className="w-5 h-5" />
          </button>
          <div className="flex-1">
            <h1 className="text-lg font-medium">PHQ-9 抑郁筛查量表</h1>
            <p className="text-xs text-dark-muted">问题 {currentQuestion + 1} / 9</p>
          </div>
        </div>
        {/* 进度条 */}
        <div className="h-1 bg-dark-border">
          <div 
            className="h-full bg-primary transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      </header>
      
      <main className="flex-1 px-4 py-6 max-w-lg mx-auto w-full">
        {/* 说明 */}
        {currentQuestion === 0 && (
          <div className="bg-primary/10 border border-primary/30 rounded-xl p-4 mb-6">
            <p className="text-sm leading-relaxed">
              以下问题询问的是<strong>过去两周内</strong>您的感受。请根据实际情况选择最符合的选项。
            </p>
          </div>
        )}
        
        {/* 问题 */}
        <div className="mb-8">
          <h2 className="text-lg font-medium leading-relaxed mb-2">
            {currentQuestion + 1}. {PHQ9_QUESTIONS[currentQuestion]}
          </h2>
          {currentQuestion === 8 && (
            <p className="text-sm text-orange-400">
              ⚠️ 如果您有任何自伤念头，请立即寻求帮助
            </p>
          )}
        </div>
        
        {/* 选项 */}
        <div className="space-y-3">
          {OPTIONS.map((option) => (
            <button
              key={option.value}
              onClick={() => handleAnswer(option.value)}
              className={`w-full p-4 rounded-xl border text-left transition-all ${
                answers[currentQuestion] === option.value
                  ? 'bg-primary/20 border-primary'
                  : 'bg-dark-card border-dark-border hover:border-primary/50'
              }`}
            >
              <div className="flex items-center gap-3">
                <div className={`w-5 h-5 rounded-full border-2 flex items-center justify-center ${
                  answers[currentQuestion] === option.value
                    ? 'border-primary bg-primary'
                    : 'border-dark-muted'
                }`}>
                  {answers[currentQuestion] === option.value && (
                    <div className="w-2 h-2 bg-white rounded-full" />
                  )}
                </div>
                <div>
                  <div className="font-medium">{option.label}</div>
                  <div className="text-xs text-dark-muted">{option.description}</div>
                </div>
              </div>
            </button>
          ))}
        </div>
      </main>
      
      {/* 底部导航 */}
      <footer className="sticky bottom-0 bg-dark-bg/95 backdrop-blur border-t border-dark-border p-4">
        <div className="flex gap-3 max-w-lg mx-auto">
          <button
            onClick={handlePrev}
            disabled={currentQuestion === 0}
            className={`flex-1 py-3 rounded-xl font-medium flex items-center justify-center gap-2 transition-colors ${
              currentQuestion === 0
                ? 'bg-dark-card text-dark-muted'
                : 'bg-dark-card border border-dark-border hover:bg-dark-border'
            }`}
          >
            <ChevronLeft className="w-5 h-5" />
            上一题
          </button>
          <button
            onClick={handleNext}
            disabled={answers[currentQuestion] === null}
            className={`flex-1 py-3 rounded-xl font-medium flex items-center justify-center gap-2 transition-colors ${
              answers[currentQuestion] === null
                ? 'bg-dark-card text-dark-muted'
                : 'bg-primary text-white hover:bg-primary-dark'
            }`}
          >
            {currentQuestion === 8 ? '查看结果' : '下一题'}
            <ChevronRight className="w-5 h-5" />
          </button>
        </div>
      </footer>
    </div>
  )
}

export default PHQ9Page
