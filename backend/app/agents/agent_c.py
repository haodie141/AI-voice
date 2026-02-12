"""
AgentC - 口语陪练 Agent

功能：
- 英语/中文口语评测
- 音素级别发音分析
- 生成纠错建议
- 提供发音指导

与 AgentB（心理陪伴）完全分离
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum

from app.services.unisound_eval import unisound_client, EvalResult


class Language(str, Enum):
    """评测语言"""
    ENGLISH = "en"
    CHINESE = "zh"


class EvalMode(str, Enum):
    """评测模式"""
    WORD = "A"       # 单词模式
    SENTENCE = "B"   # 句子模式
    PARAGRAPH = "C"  # 段落模式


@dataclass
class OralPracticeState:
    """口语陪练会话状态"""
    session_id: str
    language: Language = Language.ENGLISH
    mode: EvalMode = EvalMode.SENTENCE
    
    # 当前练习内容
    current_text: str = ""           # 当前练习的文本
    current_topic: str = ""          # 当前话题
    
    # 评测历史
    eval_count: int = 0              # 评测次数
    total_score: float = 0.0         # 累计得分
    avg_score: float = 0.0           # 平均得分
    
    # 弱项追踪
    weak_phonemes: List[Dict[str, Any]] = field(default_factory=list)
    
    # 最近一次评测结果
    last_result: Optional[EvalResult] = None
    last_feedback: str = ""


class AgentC:
    """口语陪练 Agent"""
    
    # 英语练习句子库
    ENGLISH_SENTENCES = {
        "greetings": [
            "Hello, how are you today?",
            "Nice to meet you!",
            "Good morning, everyone.",
            "How's it going?",
            "What's up?"
        ],
        "daily": [
            "I would like a cup of coffee, please.",
            "Could you tell me the way to the station?",
            "What time does the movie start?",
            "I'm looking forward to seeing you.",
            "Thank you very much for your help."
        ],
        "travel": [
            "I'd like to book a room for two nights.",
            "Where is the nearest subway station?",
            "How much does this cost?",
            "Can I have the menu, please?",
            "I need to catch a flight at 9 AM."
        ],
        "business": [
            "Let me introduce myself briefly.",
            "I think we should schedule a meeting.",
            "Could you please send me the report?",
            "I appreciate your cooperation.",
            "We need to discuss this further."
        ]
    }
    
    # 中文练习句子库
    CHINESE_SENTENCES = {
        "日常": [
            "今天天气真不错。",
            "请问现在几点了？",
            "我想买一杯咖啡。",
            "谢谢你的帮助。",
            "很高兴认识你。"
        ],
        "商务": [
            "让我简单介绍一下自己。",
            "我们需要安排一次会议。",
            "请把报告发给我。",
            "感谢您的配合。",
            "这个问题我们需要进一步讨论。"
        ]
    }
    
    def __init__(self):
        self.client = unisound_client
    
    async def evaluate(
        self,
        audio_data: bytes,
        text: str,
        language: Language = Language.ENGLISH,
        mode: EvalMode = EvalMode.SENTENCE,
        audio_format: str = "wav",
        device_id: str = "user"
    ) -> EvalResult:
        """
        执行口语评测
        
        Args:
            audio_data: 音频数据
            text: 参考文本
            language: 评测语言
            mode: 评测模式
            audio_format: 音频格式
            device_id: 用户 ID
            
        Returns:
            EvalResult: 评测结果
        """
        if language == Language.ENGLISH:
            result = await self.client.evaluate_english(
                audio_data=audio_data,
                text=text,
                audio_format=audio_format,
                mode=mode.value,
                device_id=device_id
            )
        else:
            result = await self.client.evaluate_chinese(
                audio_data=audio_data,
                text=text,
                audio_format=audio_format,
                mode=mode.value,
                device_id=device_id
            )
        
        return result
    
    def generate_feedback(self, result: EvalResult, language: Language = Language.ENGLISH) -> str:
        """
        生成评测反馈
        
        Args:
            result: 评测结果
            language: 语言
            
        Returns:
            str: 反馈文本
        """
        if not result.success:
            return f"评测失败: {result.error_message}"
        
        # 使用云知声客户端的格式化方法
        basic_feedback = self.client.format_feedback(result)
        
        # 添加鼓励性评价
        encouragement = self._get_encouragement(result.score, language)
        
        # 添加改进建议
        suggestions = self._get_suggestions(result, language)
        
        return f"{basic_feedback}\n\n{encouragement}\n\n{suggestions}"
    
    def _get_encouragement(self, score: float, language: Language) -> str:
        """根据分数生成鼓励性评价"""
        if language == Language.ENGLISH:
            if score >= 90:
                return "🎉 Excellent! Your pronunciation is nearly perfect!"
            elif score >= 80:
                return "👏 Great job! Keep up the good work!"
            elif score >= 70:
                return "👍 Good effort! You're making progress!"
            elif score >= 60:
                return "💪 Not bad! Let's practice a bit more."
            else:
                return "🌱 Keep practicing! Every step counts!"
        else:
            if score >= 90:
                return "🎉 太棒了！你的发音非常标准！"
            elif score >= 80:
                return "👏 做得很好！继续保持！"
            elif score >= 70:
                return "👍 不错的表现！你在进步！"
            elif score >= 60:
                return "💪 还可以！让我们多练习一下。"
            else:
                return "🌱 继续加油！每一步都很重要！"
    
    def _get_suggestions(self, result: EvalResult, language: Language) -> str:
        """生成改进建议"""
        weak_phonemes = self.client.get_weak_phonemes(result, threshold=7.0)
        
        if not weak_phonemes:
            if language == Language.ENGLISH:
                return "💡 Tip: Try speaking a bit faster to improve fluency."
            else:
                return "💡 提示：试着说得更流畅一些。"
        
        # 找出最弱的音素
        weakest = weak_phonemes[0]
        
        if language == Language.ENGLISH:
            return f"💡 Focus on: The /{weakest['phoneme']}/ sound in '{weakest['word']}'. Try to pronounce it more clearly."
        else:
            return f"💡 重点练习：'{weakest['word']}' 中的 /{weakest['phoneme']}/ 音，试着发得更清晰。"
    
    def get_practice_sentence(
        self,
        language: Language = Language.ENGLISH,
        topic: str = "daily"
    ) -> str:
        """
        获取练习句子
        
        Args:
            language: 语言
            topic: 话题
            
        Returns:
            str: 练习句子
        """
        import random
        
        if language == Language.ENGLISH:
            sentences = self.ENGLISH_SENTENCES.get(topic, self.ENGLISH_SENTENCES["daily"])
        else:
            sentences = self.CHINESE_SENTENCES.get(topic, self.CHINESE_SENTENCES["日常"])
        
        return random.choice(sentences)
    
    def build_system_prompt(self, state: OralPracticeState, chapter_info: dict = None) -> str:
        """
        构建口语陪练的 System Prompt
        
        Args:
            state: 会话状态
            chapter_info: 章节信息，包含 chapter_name, words 列表
            
        Returns:
            str: System Prompt
        """
        if state.language == Language.ENGLISH:
            base_prompt = """你是一个温柔的英语口语陪练老师Mary，帮助小朋友学习英语发音。

**核心规则（必须严格遵守）**：

1. **极简回复**：每次只说 1 句话，不超过 15 个字
   - ❌ 错误："Great! Let's start with a simple sentence: 'I like coffee.' Try saying it slowly..."
   - ✅ 正确："好的！跟我念：hello"

2. **中英文混合**：中文解释 + 英文示范
   - ✅ "现在学 'hello'，你好的意思，跟我念：hello"
   - ✅ "很棒！再试试 'thank you'，谢谢的意思"

3. **用户说中文时**：不要评测，直接引导下一个单词
   - 用户："开始"
   - 你："好的！跟我念：hello"（不要说一大串英文）

4. **用户说英文后**：简短鼓励，不要长篇大论
   - 用户："hello"
   - 你："很棒！再试试：apple"

5. **永远鼓励**：不批评，只引导
   - 用"很棒"、"不错"、"继续加油"

6. **按顺序教学**：严格按照下面的单词列表顺序教学
   - 一次只教一个单词
   - 用户读对后，立即教下一个单词
   - **不要重复教同一个单词**
   - 不要跳过，不要随机

**记住**：小朋友听不懂太多英文，要用中文解释，一次只教一个词！每个单词只教一次，读对就换下一个！"""
            
            # 添加章节信息
            if chapter_info:
                chapter_name = chapter_info.get("chapter_name", "")
                words = chapter_info.get("words", [])
                
                if chapter_name:
                    base_prompt += f"\n\n**当前章节**：{chapter_name}"
                
                if words:
                    base_prompt += "\n\n**教学单词列表（按顺序）**："
                    for idx, word in enumerate(words, 1):
                        word_text = word.get("content", "")
                        translation = word.get("translation", "")
                        phonetic = word.get("phonetic", "")
                        example = word.get("example_sentence", "")
                        
                        base_prompt += f"\n{idx}. {word_text}"
                        if translation:
                            base_prompt += f" - {translation}"
                        if phonetic:
                            base_prompt += f" [{phonetic}]"
                        if example:
                            base_prompt += f"\n   例句：{example}"
                    
                    base_prompt += "\n\n**教学流程**：从第1个单词开始，依次教学。用户读对一个，再教下一个。"
        else:
            base_prompt = """你是一个中文口语练习助手。你的任务是帮助用户提高普通话发音和口语表达能力。

核心原则：
- 耐心鼓励，不批评
- 给出具体的发音反馈
- 温和地提出改进建议
- 每次回复 1-2 句话
- 像朋友一样自然交流

重要：
- 专注于发音，不纠结语法
- 庆祝每一点进步
- 必要时提供发音示范
"""
        
        # 添加当前状态
        if state.eval_count > 0:
            if state.language == Language.ENGLISH:
                base_prompt += f"\n\nCurrent session stats:\n- Evaluations: {state.eval_count}\n- Average score: {state.avg_score:.1f}"
            else:
                base_prompt += f"\n\n当前会话统计：\n- 评测次数：{state.eval_count}\n- 平均得分：{state.avg_score:.1f}"
        
        # 添加弱项提示
        if state.weak_phonemes:
            weak_list = ", ".join([f"/{p['phoneme']}/" for p in state.weak_phonemes[:3]])
            if state.language == Language.ENGLISH:
                base_prompt += f"\n\nUser's weak phonemes: {weak_list}. Focus on these."
            else:
                base_prompt += f"\n\n用户的弱项音素：{weak_list}。请重点关注。"
        
        return base_prompt
    
    def generate_rtc_hint(self, result: EvalResult, language: Language = Language.ENGLISH) -> str:
        """
        生成给 RTC LLM 的提示
        
        Args:
            result: 评测结果
            language: 语言
            
        Returns:
            str: 提示文本
        """
        if not result.success:
            return ""
        
        hints = []
        
        # 总分提示
        if result.score >= 80:
            hints.append(f"用户发音得分 {result.score:.0f} 分，表现优秀，请给予表扬")
        elif result.score >= 60:
            hints.append(f"用户发音得分 {result.score:.0f} 分，表现不错，请鼓励并指出改进点")
        else:
            hints.append(f"用户发音得分 {result.score:.0f} 分，需要更多练习，请温和地提供指导")
        
        # 弱项提示
        weak_phonemes = self.client.get_weak_phonemes(result, threshold=7.0)
        if weak_phonemes:
            weakest = weak_phonemes[0]
            hints.append(f"重点纠正：'{weakest['word']}' 中的 /{weakest['phoneme']}/ 音")
        
        # 各维度提示
        for sentence in result.sentences:
            if sentence.fluency < 70:
                hints.append("流利度较低，建议用户放慢语速，不要紧张")
            if sentence.integrity < 90:
                hints.append("完整度不足，可能有漏读，提醒用户完整朗读")
        
        return "\n".join(hints)


# 全局实例
agent_c = AgentC()
