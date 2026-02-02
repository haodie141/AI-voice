"""
情绪检测服务
用于在 workflow 模式下手动触发心理陪伴 Function Calling
"""
import asyncio
from typing import Optional, Dict, List


class EmotionDetector:
    """情绪检测器"""
    
    # 情绪关键词映射
    EMOTION_KEYWORDS = {
        "焦虑": ["焦虑", "紧张", "担心", "害怕", "恐惧", "不安"],
        "抑郁": ["抑郁", "难过", "悲伤", "沮丧", "低落", "郁闷", "痛苦"],
        "压力": ["压力", "压迫", "喘不过气", "撑不住"],
        "愤怒": ["愤怒", "生气", "气愤", "恼火", "火大"],
        "孤独": ["孤独", "寂寞", "孤单", "无助", "没人理解"]
    }
    
    # 安抚语映射
    COMFORT_PHRASES = {
        "焦虑": "我懂这种感觉，让我帮你找找应对方法...",
        "抑郁": "我在这里陪着你，我们一起看看...",
        "压力": "压力大的时候确实很难受，让我帮你...",
        "愤怒": "我理解你的感受，深呼吸，我们慢慢说...",
        "孤独": "你不是一个人，我一直在这里..."
    }
    
    def detect_emotion(self, text: str) -> Optional[str]:
        """
        检测文本中的情绪
        
        Args:
            text: 用户输入文本
            
        Returns:
            检测到的情绪类型，如果没有检测到则返回 None
        """
        text = (text or "").strip()
        if not text:
            return None
        
        for emotion, keywords in self.EMOTION_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                return emotion
        
        return None
    
    def get_comfort_phrase(self, emotion: str) -> str:
        """
        获取对应情绪的安抚语
        
        Args:
            emotion: 情绪类型
            
        Returns:
            安抚语文本
        """
        return self.COMFORT_PHRASES.get(emotion, "我理解你的感受，让我帮你...")
    
    def extract_keywords(self, text: str) -> List[str]:
        """
        从文本中提取关键词
        
        Args:
            text: 用户输入文本
            
        Returns:
            关键词列表
        """
        keywords = []
        
        if "工作" in text:
            keywords.append("工作")
        if "学习" in text or "学业" in text:
            keywords.append("学习")
        if "人际" in text or "朋友" in text or "关系" in text:
            keywords.append("人际关系")
        if "家庭" in text or "父母" in text or "家人" in text:
            keywords.append("家庭")
        if "恋爱" in text or "感情" in text or "男友" in text or "女友" in text:
            keywords.append("恋爱")
        
        return keywords
    
    async def handle_emotion(
        self,
        emotion: str,
        user_text: str,
        send_tts_callback,
        interrupt_callback
    ) -> Optional[str]:
        """
        处理检测到的情绪
        
        Args:
            emotion: 检测到的情绪类型
            user_text: 用户输入文本
            send_tts_callback: 发送 TTS 的回调函数
            interrupt_callback: 打断 RTC LLM 的回调函数
            
        Returns:
            心理案例内容，如果处理失败则返回 None
        """
        try:
            print(f"🎯 [Emotion Detected] {emotion} in '{user_text}'")
            
            # 1. 打断 RTC LLM
            await interrupt_callback()
            await asyncio.sleep(0.1)
            
            # 2. 发送安抚语
            comfort = self.get_comfort_phrase(emotion)
            await send_tts_callback(comfort, interrupt_mode=1)
            print(f"💬 [Comfort Sent] {comfort}")
            
            # 3. 调用 Function Calling 模块
            import sys
            import os
            
            # 动态导入 Function Calling 模块
            backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            fc_src_path = os.path.join(backend_dir, 'AIvoice-line1', 'src')
            if fc_src_path not in sys.path:
                sys.path.insert(0, fc_src_path)
            
            from utils.function_calling import get_fc_handler
            
            workspace_path = os.path.join(backend_dir, 'AIvoice-line1')
            fc_handler = get_fc_handler(workspace_path)
            
            # 4. 提取关键词
            keywords = self.extract_keywords(user_text)
            
            # 5. 搜索心理案例
            result = await fc_handler.search_psychology_cases(
                emotion=emotion,
                keywords=keywords if keywords else None,
                intensity="中度"
            )
            
            # 6. 构造回复文本
            if isinstance(result, dict) and "case" in result:
                case = result["case"]
                response_text = f"{case.get('situation', '')}\n\n{case.get('solution', '')}"
            else:
                response_text = str(result)
            
            # 7. 限制长度
            if len(response_text) > 200:
                response_text = response_text[:200] + "..."
            
            # 8. 等待安抚语播完后发送案例
            await asyncio.sleep(2)
            await send_tts_callback(response_text, interrupt_mode=2)
            print(f"✅ [Psychology Case Sent] Length={len(response_text)}")
            
            return response_text
            
        except Exception as e:
            print(f"❌ [Emotion Handler Error] {e}")
            import traceback
            traceback.print_exc()
            return None


# 全局单例
_emotion_detector = None


def get_emotion_detector() -> EmotionDetector:
    """获取情绪检测器单例"""
    global _emotion_detector
    if _emotion_detector is None:
        _emotion_detector = EmotionDetector()
    return _emotion_detector
