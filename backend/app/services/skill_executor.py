"""
技能执行器

负责执行 AgentB 提出的技能提案
"""

from typing import Dict, Any, List
from datetime import datetime, timedelta
from app.dual_agent.session_state import SkillProposal


class SkillExecutor:
    """技能执行器"""
    
    def __init__(self):
        # 模拟数据库存储
        self._todos: Dict[str, List[Dict[str, Any]]] = {}
        self._mood_journals: Dict[str, List[Dict[str, Any]]] = {}
        self._speaking_feedbacks: Dict[str, List[Dict[str, Any]]] = {}
    
    async def execute(self, proposal: SkillProposal, user_id: str) -> Dict[str, Any]:
        """
        执行技能
        
        Returns:
            {
                "success": True/False,
                "result": {...},
                "message": "..."
            }
        """
        skill = proposal.skill
        args = proposal.args
        
        try:
            if skill == "todo_add":
                return await self._todo_add(user_id, args)
            elif skill == "todo_list":
                return await self._todo_list(user_id, args)
            elif skill == "speaking_feedback":
                return await self._speaking_feedback(user_id, args)
            elif skill == "mood_journal":
                return await self._mood_journal(user_id, args)
            else:
                return {
                    "success": False,
                    "error": f"Unknown skill: {skill}"
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    async def _todo_add(self, user_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """添加待办"""
        text = args.get("text", "")
        due = args.get("due", "tomorrow")
        
        if user_id not in self._todos:
            self._todos[user_id] = []
        
        todo = {
            "id": len(self._todos[user_id]) + 1,
            "text": text,
            "due": due,
            "status": "pending",
            "created_at": datetime.now().isoformat()
        }
        
        self._todos[user_id].append(todo)
        
        return {
            "success": True,
            "result": todo,
            "message": f"已添加待办：{text}"
        }
    
    async def _todo_list(self, user_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """查询待办"""
        todos = self._todos.get(user_id, [])
        pending = [t for t in todos if t["status"] == "pending"]
        
        return {
            "success": True,
            "result": {
                "total": len(todos),
                "pending": len(pending),
                "todos": pending
            },
            "message": f"你有 {len(pending)} 个待办事项"
        }
    
    async def _speaking_feedback(self, user_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """生成口语纠错报告"""
        turn_id = args.get("turn_id", 0)
        
        # 模拟生成反馈报告
        feedback = {
            "turn_id": turn_id,
            "fluency": 6,
            "grammar": 5,
            "pronunciation": 6,
            "top_errors": ["过去式", "冠词a/the"],
            "better_sentences": [
                "I went there last year.",
                "I'd like to book a room."
            ],
            "created_at": datetime.now().isoformat()
        }
        
        if user_id not in self._speaking_feedbacks:
            self._speaking_feedbacks[user_id] = []
        
        self._speaking_feedbacks[user_id].append(feedback)
        
        return {
            "success": True,
            "result": feedback,
            "message": "已生成口语反馈报告"
        }
    
    async def _mood_journal(self, user_id: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """保存情绪日记"""
        emotion = args.get("emotion", "neutral")
        note = args.get("note", "")
        
        if user_id not in self._mood_journals:
            self._mood_journals[user_id] = []
        
        journal = {
            "id": len(self._mood_journals[user_id]) + 1,
            "emotion": emotion,
            "note": note,
            "created_at": datetime.now().isoformat()
        }
        
        self._mood_journals[user_id].append(journal)
        
        return {
            "success": True,
            "result": journal,
            "message": "已保存情绪日记"
        }
    
    def should_execute(self, proposal: SkillProposal) -> bool:
        """判断是否应该执行技能"""
        # 需要确认的技能不自动执行
        if proposal.need_confirmation:
            return False
        
        # 置信度太低不执行
        if proposal.confidence < 0.7:
            return False
        
        return True


# 全局实例
skill_executor = SkillExecutor()
