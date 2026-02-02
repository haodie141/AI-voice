"""
故事检索器 - 使用 Embedding 检索合适的心理陪伴故事
"""

import os
import re
from typing import List, Dict, Any, Optional


class StoryRetriever:
    """故事检索器"""
    
    def __init__(self):
        self.stories = self._load_stories()
        print(f"✅ [StoryRetriever] Loaded {len(self.stories)} stories")
    
    def _load_stories(self) -> List[Dict[str, Any]]:
        """加载故事文案库"""
        stories = []
        
        # 读取故事文件
        story_file = os.path.join(
            os.path.dirname(__file__),
            "..", "config", "inspiring_stories.md"
        )
        
        if not os.path.exists(story_file):
            print(f"⚠️ [StoryRetriever] Story file not found: {story_file}")
            return stories
        
        with open(story_file, "r", encoding="utf-8") as f:
            content = f.read()
        
        # 解析故事
        # 按 ## 分割类别
        categories = re.split(r'\n## 关于', content)
        
        for category_block in categories[1:]:  # 跳过第一个（标题部分）
            lines = category_block.strip().split('\n')
            if not lines:
                continue
            
            category = lines[0].strip()  # 类别名称
            
            # 按 ### 分割故事
            story_blocks = re.split(r'\n### ', '\n'.join(lines[1:]))
            
            for story_block in story_blocks[1:]:  # 跳过第一个（空的）
                story_lines = story_block.strip().split('\n')
                if len(story_lines) < 2:
                    continue
                
                title = story_lines[0].strip()
                content = '\n'.join(story_lines[1:]).strip()
                
                stories.append({
                    "category": category,
                    "title": title,
                    "content": content,
                    "keywords": self._extract_keywords(category, title, content)
                })
        
        return stories
    
    def _extract_keywords(self, category: str, title: str, content: str) -> List[str]:
        """提取故事关键词"""
        keywords = [category.lower()]
        
        # 添加类别相关关键词
        category_map = {
            "焦虑": ["anxious", "worry", "nervous", "fear"],
            "抑郁": ["depressed", "sad", "hopeless"],
            "压力": ["stressed", "pressure", "overwhelmed"],
            "孤独": ["lonely", "alone", "isolated"],
            "自我怀疑": ["doubt", "insecure", "uncertain"]
        }
        
        if category in category_map:
            keywords.extend(category_map[category])
        
        return keywords
    
    def should_tell_story(
        self,
        user_text: str,
        emotion: str,
        emotion_score: float,
        turn_count: int
    ) -> bool:
        """
        判断是否应该讲故事
        
        触发条件：
        1. 用户表达强烈负面情绪（score > 0.6）
        2. 对话轮数 >= 3（建立了一定信任）
        3. 最近没有讲过故事（避免过度使用）
        """
        # 强烈负面情绪
        negative_emotions = ["anxious", "sad", "angry", "depressed", "stressed", "lonely"]
        if emotion in negative_emotions and emotion_score > 0.5:
            # 对话轮数足够
            if turn_count >= 3:
                print(f"📖 [StoryRetriever] Story trigger: emotion={emotion}, score={emotion_score:.2f}, turns={turn_count}")
                return True
        
        # 用户明确表达困惑或需要帮助
        help_keywords = ["怎么办", "不知道", "迷茫", "困惑", "帮帮我"]
        if any(kw in user_text for kw in help_keywords):
            if turn_count >= 2:
                print(f"📖 [StoryRetriever] Story trigger: help request detected")
                return True
        
        return False
    
    def retrieve_story(
        self,
        emotion: str,
        user_text: str = ""
    ) -> Optional[Dict[str, Any]]:
        """
        检索合适的故事
        
        简化版本：基于情绪类别匹配
        未来可以升级为 Embedding 检索
        """
        # 情绪到类别的映射
        emotion_to_category = {
            "anxious": "焦虑",
            "sad": "抑郁",
            "angry": "压力",
            "depressed": "抑郁",
            "stressed": "压力",
            "lonely": "孤独",
            "doubt": "自我怀疑",
        }
        
        target_category = emotion_to_category.get(emotion, "焦虑")
        
        # 查找匹配的故事
        matching_stories = [
            story for story in self.stories
            if story["category"] == target_category
        ]
        
        if not matching_stories:
            print(f"⚠️ [StoryRetriever] No stories found for category: {target_category}")
            return None
        
        # 简单策略：返回第一个故事
        # 未来可以添加：
        # 1. 记录已使用的故事，避免重复
        # 2. 根据用户文本相似度排序
        # 3. 使用 Embedding 检索最相关的故事
        selected_story = matching_stories[0]
        
        print(f"📖 [StoryRetriever] Retrieved story:")
        print(f"   - Category: {selected_story['category']}")
        print(f"   - Title: {selected_story['title']}")
        print(f"   - Content length: {len(selected_story['content'])} chars")
        
        return selected_story


# 全局实例
story_retriever = StoryRetriever()
