"""
Fast Router Service
- 从 MD 文件加载规则回复
- 使用 Embedding 相似度匹配判断是否必须进工作流
"""
from __future__ import annotations

import os
import re
import random
import time
from typing import Optional, Tuple, List, Dict
from functools import lru_cache

import numpy as np

# 配置文件路径
CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
FAST_REPLIES_PATH = os.path.join(CONFIG_DIR, "fast_replies.md")
MUST_WORKFLOW_SAMPLES_PATH = os.path.join(CONFIG_DIR, "must_workflow_samples.md")

# Embedding 相似度阈值
WORKFLOW_SIMILARITY_THRESHOLD = float(os.getenv("WORKFLOW_SIMILARITY_THRESHOLD", "0.85"))

# 是否启用 Embedding（默认关闭，因为云端调用会增加 50-200ms 延迟）
EMBEDDING_ENABLED = os.getenv("FAST_ROUTER_EMBEDDING_ENABLED", "false").lower() in ("1", "true", "yes")


class FastRouterService:
    """Fast Router 服务：规则回复 + Embedding 相似度匹配"""
    
    def __init__(self):
        self._rules: List[Dict] = []
        self._workflow_samples: List[str] = []
        self._workflow_embeddings: Optional[np.ndarray] = None
        self._embedding_client = None
        self._last_rules_mtime: float = 0
        self._last_samples_mtime: float = 0
        
    def _load_rules_if_changed(self) -> None:
        """热加载规则文件（文件变化时重新加载）"""
        try:
            mtime = os.path.getmtime(FAST_REPLIES_PATH)
            if mtime <= self._last_rules_mtime:
                return
            self._last_rules_mtime = mtime
            
            with open(FAST_REPLIES_PATH, "r", encoding="utf-8") as f:
                content = f.read()
            
            self._rules = []
            blocks = content.split("---")
            for block in blocks:
                block = block.strip()
                if not block or block.startswith("#"):
                    continue
                
                rule = self._parse_rule_block(block)
                if rule:
                    self._rules.append(rule)
            
            print(f"⚡ [FastRouter] Loaded {len(self._rules)} rules from {FAST_REPLIES_PATH}")
        except Exception as e:
            print(f"❌ [FastRouter] Failed to load rules: {e}")
    
    def _parse_rule_block(self, block: str) -> Optional[Dict]:
        """解析单个规则块"""
        lines = block.strip().split("\n")
        rule = {"name": "", "pattern": None, "replies": [], "is_strong": True}
        
        current_key = None
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            
            if line.startswith("name:"):
                rule["name"] = line[5:].strip()
            elif line.startswith("pattern:"):
                pattern_str = line[8:].strip()
                try:
                    rule["pattern"] = re.compile(pattern_str, re.IGNORECASE)
                except re.error as e:
                    print(f"❌ [FastRouter] Invalid pattern '{pattern_str}': {e}")
                    return None
            elif line.startswith("is_strong:"):
                rule["is_strong"] = line[10:].strip().lower() == "true"
            elif line.startswith("replies:"):
                current_key = "replies"
            elif line.startswith("- ") and current_key == "replies":
                rule["replies"].append(line[2:].strip())
        
        if rule["pattern"] and rule["replies"]:
            return rule
        return None
    
    def _load_workflow_samples_if_changed(self) -> None:
        """热加载工作流样本文件"""
        try:
            mtime = os.path.getmtime(MUST_WORKFLOW_SAMPLES_PATH)
            if mtime <= self._last_samples_mtime:
                return
            self._last_samples_mtime = mtime
            
            with open(MUST_WORKFLOW_SAMPLES_PATH, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            samples = []
            for line in lines:
                line = line.strip()
                if line and not line.startswith("#"):
                    samples.append(line)
            
            self._workflow_samples = samples
            self._workflow_embeddings = None  # 清空缓存，下次使用时重新计算
            print(f"⚡ [FastRouter] Loaded {len(samples)} workflow samples from {MUST_WORKFLOW_SAMPLES_PATH}")
        except Exception as e:
            print(f"❌ [FastRouter] Failed to load workflow samples: {e}")
    
    def _get_embedding_client(self):
        """获取 Embedding 客户端（懒加载）"""
        if self._embedding_client is not None:
            return self._embedding_client
        
        try:
            from volcenginesdkarkruntime import Ark
            
            api_key = os.getenv("VOLC_ARK_API_KEY") or os.getenv("ARK_API_KEY")
            if not api_key:
                print("⚠️ [FastRouter] No ARK_API_KEY found, embedding disabled")
                return None
            
            self._embedding_client = Ark(api_key=api_key)
            return self._embedding_client
        except ImportError:
            print("⚠️ [FastRouter] volcenginesdkarkruntime not installed, embedding disabled")
            return None
        except Exception as e:
            print(f"❌ [FastRouter] Failed to init embedding client: {e}")
            return None
    
    def _get_embedding(self, text: str) -> Optional[np.ndarray]:
        """获取文本的 Embedding 向量"""
        client = self._get_embedding_client()
        if client is None:
            return None
        
        try:
            # 使用火山方舟的 Embedding 模型
            model = os.getenv("VOLC_EMBEDDING_MODEL", "doubao-embedding")
            resp = client.embeddings.create(
                model=model,
                input=[text]
            )
            if resp.data and len(resp.data) > 0:
                return np.array(resp.data[0].embedding)
        except Exception as e:
            print(f"❌ [FastRouter] Embedding failed: {e}")
        return None
    
    def _get_workflow_embeddings(self) -> Optional[np.ndarray]:
        """获取所有工作流样本的 Embedding（带缓存）"""
        if self._workflow_embeddings is not None:
            return self._workflow_embeddings
        
        self._load_workflow_samples_if_changed()
        if not self._workflow_samples:
            return None
        
        client = self._get_embedding_client()
        if client is None:
            return None
        
        try:
            model = os.getenv("VOLC_EMBEDDING_MODEL", "doubao-embedding")
            resp = client.embeddings.create(
                model=model,
                input=self._workflow_samples
            )
            if resp.data:
                embeddings = [np.array(d.embedding) for d in resp.data]
                self._workflow_embeddings = np.array(embeddings)
                print(f"⚡ [FastRouter] Cached {len(embeddings)} workflow embeddings")
                return self._workflow_embeddings
        except Exception as e:
            print(f"❌ [FastRouter] Batch embedding failed: {e}")
        return None
    
    def _cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """计算余弦相似度"""
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))
    
    def rule_based_quick_reply(self, user_text: str) -> Optional[Tuple[str, bool]]:
        """
        规则匹配快速回复
        返回 (回复内容, 是否强意图匹配) 或 None
        """
        self._load_rules_if_changed()
        
        text = (user_text or "").strip()
        if not text:
            return (random.choice(["我在呢，你说，我在听。", "怎么没声音啦？我在听哦。"]), False)
        
        for rule in self._rules:
            if rule["pattern"].search(text):
                reply = random.choice(rule["replies"])
                return (reply, rule["is_strong"])
        
        # 兜底回复
        return (random.choice([
            "我在听呢，你说。",
            "嗯嗯，你说吧，我在听。",
            "我在的，请继续。"
        ]), False)
    
    def must_workflow_by_embedding(self, user_text: str) -> Tuple[bool, float]:
        """
        使用 Embedding 相似度判断是否必须进工作流
        返回 (是否必须进工作流, 最大相似度)
        """
        text = (user_text or "").strip()
        if not text:
            return (False, 0.0)
        
        # 获取用户输入的 Embedding
        t0 = time.perf_counter()
        user_embedding = self._get_embedding(text)
        if user_embedding is None:
            return (False, 0.0)
        
        # 获取工作流样本的 Embeddings
        workflow_embeddings = self._get_workflow_embeddings()
        if workflow_embeddings is None or len(workflow_embeddings) == 0:
            return (False, 0.0)
        
        # 计算与所有样本的相似度，取最大值
        similarities = [self._cosine_similarity(user_embedding, we) for we in workflow_embeddings]
        max_sim = max(similarities) if similarities else 0.0
        max_idx = similarities.index(max_sim) if similarities else -1
        
        t_cost = (time.perf_counter() - t0) * 1000
        
        if max_sim >= WORKFLOW_SIMILARITY_THRESHOLD:
            matched_sample = self._workflow_samples[max_idx] if max_idx >= 0 else "unknown"
            print(f"🔄 [FastRouter] Embedding match: sim={max_sim:.3f} >= {WORKFLOW_SIMILARITY_THRESHOLD}, "
                  f"matched='{matched_sample[:30]}...', cost={t_cost:.1f}ms")
            return (True, max_sim)
        else:
            print(f"⚡ [FastRouter] Embedding no match: max_sim={max_sim:.3f} < {WORKFLOW_SIMILARITY_THRESHOLD}, "
                  f"cost={t_cost:.1f}ms")
            return (False, max_sim)
    
    def must_workflow_hybrid(self, user_text: str) -> bool:
        """
        混合判断是否必须进工作流：
        严格模式：只有明确命中必须走工作流的意图才返回 True，否则统统交给 FastLLM。
        """
        text = (user_text or "").strip()
        if not text:
            return False
        
        # 1. 作业相关 (Homework) - 核心业务，必须进工作流
        if re.search(r"(作业|题目|考试|复习|预习|练习|功课|背诵|默写)", text):
            print(f"🔄 [FastRouter] Workflow match: homework")
            return True
            
        # 2. 工具调用类 (Tools) - 天气、新闻、导航等需要联网或本地API
        tool_patterns = re.compile(
            r"(天气|新闻|热搜|股价|汇率|定位|路线|导航|附近|位置|医院|药店|地图|交通|公交|地铁|几点了|星期几)",
            re.IGNORECASE
        )
        if tool_patterns.search(text):
            print(f"🔄 [FastRouter] Workflow match: tool_patterns")
            return True

        # 3. 明确的任务指令 (Specific Tasks) - 提醒、闹钟、预约
        # 移除宽泛的 "创建", "搜索" 等，避免误判
        task_patterns = re.compile(r"(提醒|闹钟|待办|预约|挂号|日程|日历)")
        if task_patterns.search(text):
            print(f"🔄 [FastRouter] Workflow match: task_patterns")
            return True
        
        # 4. 故事生成 (Story) - 如果需要长文本故事生成
        if re.search(r"(讲个故事|讲故事|说个故事|想听故事|再讲一个|故事书)", text):
            print(f"🔄 [FastRouter] Workflow match: story request")
            return True

        # 5. 口语练习 (Speaking Practice)
        if re.search(r"(练习口语|英语发音|朗读|跟读|对话练习|纠正发音|口语训练)", text):
            print(f"🔄 [FastRouter] Workflow match: speaking_practice")
            return True
            
        # 6. 多步骤流程控制 (Flow Control)
        # 仅保留明确的流程控制词
        if re.search(r"(上一步|下一步|接下来怎么做|然后呢)", text):
            print(f"🔄 [FastRouter] Workflow match: flow_control")
            return True
        
        # === 以下类别已移除，转交 FastLLM 处理 ===
        # - 记忆检索 (Memory Retrieval): FastLLM 已有 History
        # - 复杂事实 (Complex Fact): FastLLM 知识库足够
        # - 宽泛任务 (Broad Tasks): "搜索", "买" 等

        # 7. Embedding 相似度判断（可选，默认关闭）
        if EMBEDDING_ENABLED:
            must_wf, sim = self.must_workflow_by_embedding(text)
            return must_wf
        
        # 默认：不进工作流，走 FastLLM
        return False


# 单例
fast_router_service = FastRouterService()
