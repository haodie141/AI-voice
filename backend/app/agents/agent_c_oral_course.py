"""
口语陪练课程模式的 Agent C
专注于引导用户学习课程内容，不使用云知声 API
"""
import asyncio
import json
from typing import Dict, List, Optional
from datetime import datetime

from app.services.oral_course_service import OralCourseService
from app.database import SessionLocal


class OralCourseAgent:
    """口语陪练课程 Agent"""
    
    def __init__(self):
        self.current_words: List[Dict] = []
        self.current_word_index: int = 0
        self.practice_record_id: Optional[str] = None
        self.user_id: Optional[str] = None
        self.db = None
        self.service = None
    
    def initialize(self, user_id: str, task_id: str):
        """初始化课程学习"""
        self.user_id = user_id
        self.practice_record_id = task_id
        self.db = SessionLocal()
        self.service = OralCourseService(self.db)
        
        # 创建练习记录
        self.service.create_practice_record(user_id, task_id)
        
        # 获取学习内容
        content = self.service.get_current_learning_content(user_id)
        
        if "error" not in content:
            self.current_words = content["words"]
            self.current_word_index = content["current_word_index"]
            
            # 获取最近错误的单词
            recent_mistakes = content.get("recent_mistakes", [])
            
            # 如果有错误单词，优先复习
            if recent_mistakes:
                mistake_words = [m["content"] for m in recent_mistakes[:3]]
                # 将错误单词插入到当前学习列表前面
                for word_content in reversed(mistake_words):
                    for word in self.current_words:
                        if word["content"] == word_content:
                            self.current_words.insert(0, word)
                            break
        
        return content
    
    def get_welcome_message(self, content: Dict) -> str:
        """生成欢迎语"""
        chapter_name = content.get("chapter", {}).get("name", "")
        recent_mistakes = content.get("recent_mistakes", [])
        
        welcome = f"你好！我是你的英语口语陪练老师 Mary。"
        
        if recent_mistakes:
            mistake_words = ", ".join([m["content"] for m in recent_mistakes[:3]])
            welcome += f"\n\n上次你在这些单词上有点小困难：{mistake_words}。今天我们先复习一下这些单词，然后继续学习新内容。"
        else:
            welcome += f"\n\n今天我们要学习《{chapter_name}》。"
        
        welcome += "\n\n准备好了吗？说'开始'我们就开始学习啦！"
        
        return welcome
    
    def get_next_word(self) -> Optional[Dict]:
        """获取下一个要学习的单词"""
        if self.current_word_index >= len(self.current_words):
            return None
        
        word = self.current_words[self.current_word_index]
        return word
    
    def generate_teaching_prompt(self, word: Dict) -> str:
        """生成教学提示"""
        content = word["content"]
        translation = word.get("translation", "")
        phonetic = word.get("phonetic", "")
        example = word.get("example_sentence", "")
        
        prompt = f"很好！现在我们学习新单词：{content}"
        
        if translation:
            prompt += f"，中文意思是'{translation}'"
        
        if phonetic:
            prompt += f"，音标是 [{phonetic}]"
        
        prompt += f"。\n\n跟我念：{content}"
        
        return prompt
    
    def evaluate_user_input(self, user_text: str, expected_word: str) -> Dict:
        """
        评估用户输入（简化版，使用文本相似度）
        """
        user_text = user_text.strip().lower()
        expected_word = expected_word.strip().lower()
        
        # 移除标点符号
        import re
        user_text = re.sub(r'[^\w\s]', '', user_text)
        expected_word = re.sub(r'[^\w\s]', '', expected_word)
        
        # 计算相似度
        from difflib import SequenceMatcher
        similarity = SequenceMatcher(None, user_text, expected_word).ratio()
        score = similarity * 100
        
        is_correct = score >= 70  # 70分以上算正确
        
        return {
            "score": score,
            "is_correct": is_correct,
            "user_text": user_text,
            "expected_text": expected_word
        }
    
    def generate_feedback(self, evaluation: Dict, word: Dict) -> str:
        """生成反馈"""
        score = evaluation["score"]
        is_correct = evaluation["is_correct"]
        content = word["content"]
        
        if is_correct:
            if score >= 95:
                feedback = f"太棒了！发音非常标准！你得了 {int(score)} 分！"
            elif score >= 85:
                feedback = f"很好！发音很不错！你得了 {int(score)} 分！"
            else:
                feedback = f"不错！继续加油！你得了 {int(score)} 分！"
        else:
            feedback = f"没关系，再试一次。注意听我的发音：{content}"
            return feedback
        
        # 记录练习结果
        if self.service:
            self.service.update_practice_record(
                task_id=self.practice_record_id,
                word_content=content,
                is_correct=is_correct,
                score=score,
                user_input=evaluation["user_text"]
            )
        
        # 移动到下一个单词
        self.current_word_index += 1
        next_word = self.get_next_word()
        
        if next_word:
            # 继续下一个单词
            feedback += f"\n\n{self.generate_teaching_prompt(next_word)}"
        else:
            # 本章节学习完成
            feedback += "\n\n恭喜你！今天的学习任务完成了！你表现得非常棒！"
        
        return feedback
    
    def process_user_input(self, user_text: str) -> str:
        """处理用户输入"""
        # 记录对话
        if self.service:
            self.service.add_conversation_log(
                task_id=self.practice_record_id,
                role="user",
                content=user_text
            )
        
        # 检查是否是开始命令
        if user_text.strip() in ["开始", "开始学习", "start"]:
            first_word = self.get_next_word()
            if first_word:
                response = self.generate_teaching_prompt(first_word)
            else:
                response = "今天的学习内容已经全部完成了！"
        else:
            # 评估用户发音
            current_word = self.get_next_word()
            if current_word:
                evaluation = self.evaluate_user_input(user_text, current_word["content"])
                response = self.generate_feedback(evaluation, current_word)
            else:
                response = "今天的学习内容已经全部完成了！"
        
        # 记录 AI 回复
        if self.service:
            self.service.add_conversation_log(
                task_id=self.practice_record_id,
                role="assistant",
                content=response
            )
        
        return response
    
    async def generate_summary(self) -> str:
        """生成学习摘要（使用大模型）"""
        if not self.service:
            return ""
        
        # 获取练习记录
        detail = self.service.get_practice_detail(self.practice_record_id)
        if not detail:
            return ""
        
        # 构建摘要提示
        duration_minutes = detail.get("duration", 0) // 60
        total_words = detail.get("total_words", 0)
        correct_count = detail.get("correct_count", 0)
        wrong_count = detail.get("wrong_count", 0)
        average_score = detail.get("average_score", 0)
        
        summary = f"""本次口语陪练学习摘要：

📚 学习时长：{duration_minutes} 分钟
📝 练习单词：{total_words} 个
✅ 正确：{correct_count} 个
❌ 错误：{wrong_count} 个
📊 平均分数：{average_score:.1f} 分

"""
        
        if wrong_count > 0:
            words_wrong = detail.get("words_wrong", [])
            wrong_words = [w["content"] for w in words_wrong[:5]]
            summary += f"需要加强的单词：{', '.join(wrong_words)}\n\n"
        
        if correct_count >= total_words * 0.8:
            summary += "🎉 表现优秀！继续保持！"
        elif correct_count >= total_words * 0.6:
            summary += "👍 表现不错！继续努力！"
        else:
            summary += "💪 需要多加练习哦！"
        
        # 保存摘要
        self.service.finish_practice_record(self.practice_record_id, summary)
        
        return summary
    
    def cleanup(self):
        """清理资源"""
        if self.db:
            self.db.close()
            self.db = None
