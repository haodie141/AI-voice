from __future__ import annotations

import asyncio
import base64
import gzip

import hashlib
import hmac
import json
import os
import re
import time
import uuid

from dataclasses import dataclass, field

from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings
from app.prompts import SYSTEM_PROMPT
from app.utils.volc_rtc_token import AccessToken
from app.services.fast_router_service import fast_router_service
from app.services.dual_agent_simple import dual_agent_simple

router = APIRouter(prefix="/api/volc/ai", tags=["volc_rtc_ai"])

_last_ai_request: Dict[str, Any] = {}
_last_ai_response: Dict[str, Any] = {}

_last_voicechat_callback: Dict[str, Any] = {}

@dataclass
class VoiceSessionState:
    task_id: str
    room_id: str
    app_id: str
    target_user_id: str
    agent_user_id: str
    call_logic: str
    start_time: float
    last_user_active_time: float
    ai_speaking_until: float
    next_prompt_time: float
    last_interrupt_time: float
    # v2.3 新增：App模式控制
    app_mode: Optional[str] = None
    is_active: bool = True
    transcripts: List[Dict[str, str]] = field(default_factory=list)
    silence_count: int = 0
    last_user_utterance: str = ""
    last_user_utterance_at: float = 0.0
    last_processed_user_utterance_at: float = 0.0
    prefetch_text: str = ""
    prefetch_created_at: float = 0.0
    prefetch_inflight: bool = False
    prefetch_seed: str = ""
    prefetch_candidates: Dict[str, str] = field(default_factory=dict)
    rule_hit: bool = False # 新增：标记当前轮次是否命中本地规则回复
    # --- 耗时追踪新增字段 ---
    last_user_transcript_at: float = 0.0      # 最近一次用户说话转写到来的时间
    last_thinking_start_at: float = 0.0        # 最近一次进入 thinking 阶段的时间
    traditional_latency_recorded: bool = False # 是否已记录本轮传统模式延迟
    bridging_sent_for_utterance_at: float = 0.0
    guided_task_id: Optional[str] = None  # 引导式对话任务 ID
    # --- 口语陪练模式字段 ---
    teaching_words: List[Dict[str, str]] = field(default_factory=list)  # 当前教学单词列表
    current_word_index: int = 0  # 当前教学进度索引
    teaching_mode: str = ""  # 教学模式：new_words / review_words
    words_confirmed: List[str] = field(default_factory=list)  # 用户实际跟读确认过的单词
    eval_scores: Dict[str, float] = field(default_factory=dict)  # 每个单词的实际评测分数 {word: score}
    last_taught_word: str = ""  # 上一个刚教过的单词（next_word 推进前记录，解决竞态）
    evaluating_word: str = ""  # 当前正在评测的单词（供讯飞评测接口使用，不会被 Transcript 清除）
    word_attempt_count: int = 0  # 当前单词的用户尝试次数（每次用户发言+1，next_word时重置）

_active_sessions: Dict[str, VoiceSessionState] = {}

def _get_static_bridging_phrase(text: str) -> Optional[str]:
    """根据规则返回静态过渡语（0ms延迟）"""
    t = text.strip().lower()
    
    # 1. 作业相关
    if re.search(r"(作业|题目|考试|复习|预习|练习)", t):
        return random.choice([
            "我来看看你的作业记录哦...",
            "稍等，我查一下你的作业...",
            "让我看看还有什么作业没做..."
        ])
    
    # 2. 天气/查询相关
    if re.search(r"(天气|气温|下雨|热不热|冷不冷|查询|查一下|搜一下)", t):
        return random.choice([
            "我帮你查一下哦...",
            "正在查询最新信息...",
            "稍等，马上告诉你结果..."
        ])
        
    # 3. 故事相关
    if re.search(r"(故事|讲个|听听)", t):
        return random.choice([
            "好呀，让我想想讲哪个故事...",
            "正在为你挑选故事...",
            "马上就开始哦..."
        ])
        
    # 4. 咨询/建议相关 (v2.4 新增)
    if re.search(r"(怎么办|怎么做|建议|好不好|行不行|想法|觉得|方法|主意)", t):
        return random.choice([
            "让我想想有什么好办法...",
            "这确实值得好好想想...",
            "我有几个小建议...",
            "别急，我们一起来想办法..."
        ])

    # 5. 咨询/建议相关 (新增)
    if re.search(r"(怎么办|怎么做|建议|好不好|行不行|想法|觉得|方法|主意)", t):
        return random.choice([
            "让我想想有什么好办法...",
            "这确实值得好好想想...",
            "我有几个小建议...",
            "别急，我们一起来想办法..."
        ])

    return None

def _is_valid_viking_collection_name(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", name or ""))

def _build_rtc_token(room_id: str, user_id: str) -> str:
    if not settings.VOLC_RTC_APP_ID or not settings.VOLC_RTC_APP_KEY:
        raise HTTPException(status_code=500, detail="RTC AppId or AppKey not configured")

    token_builder = AccessToken(settings.VOLC_RTC_APP_ID, settings.VOLC_RTC_APP_KEY, room_id, user_id)
    expire_time = int(time.time()) + 24 * 3600
    token_builder.set_expire_time(expire_time)
    token_builder.add_privilege(AccessToken.PrivPublishStream, expire_time)
    token_builder.add_privilege(AccessToken.PrivSubscribeStream, expire_time)
    return token_builder.serialize()


def _normalize_viking_session_id(raw: str) -> str:
    sid = re.sub(r"[^A-Za-z0-9_]", "_", raw or "")
    if not sid or not sid[0].isalpha():
        sid = f"s_{sid}" if sid else "session"
    if len(sid) > 128:
        sid = sid[:128]
    return sid


_SMALL_TALK_PATTERNS = re.compile(
    r"(你好|哈喽|在吗|谢谢|再见|晚安|早上好|开心|难过|无聊|想你|爱你|陪我|聊聊|可以吗|行吗|可以不)",
    re.IGNORECASE,
)
_TOOL_PATTERNS = re.compile(
    r"(天气|新闻|热搜|股价|汇率|定位|路线|导航|附近|哪里|位置|医院|药店|地图|交通|公交|地铁|最新|情况|查一下|搜一下|告诉我|知道吗)",
    re.IGNORECASE,
)
_FACT_PATTERNS = re.compile(
    r"(是谁|是什么|为什么|怎么|多少|多大|哪里|什么时候|原因|原理|解释|历史|百科|定义)",
    re.IGNORECASE,
)
_COMPLEX_PATTERNS = re.compile(
    r"(为什么|怎么做|如何|看法|评价|觉得|意味|分析|了解|策略|规划|建议|方案)",
    re.IGNORECASE,
)
_IDENTITY_PATTERNS = re.compile(
    r"(你是谁|你叫什么|你是做什么的|你叫什么名字|介绍一下你|你是什么)",
    re.IGNORECASE,
)
_POSITIVE_PATTERNS = re.compile(
    r"(开心|高兴|不错|好看|好玩|美味|喜欢|棒|舒服|美丽|漂亮|哈哈|嘿嘿|有趣|好听|不错|绝了|期待|希望|愿望|梦想|美好|幸福|满足|喜欢)",
    re.IGNORECASE,
)
_PREFETCH_ACCEPT_PATTERNS = re.compile(
    r"(好啊|好的|可以|行(啊)?|嗯(嗯)?|继续|想听|听听|开始|讲吧|说吧|来吧|是的|对|可以呀|好呀|可以的|我想|勇气|温暖|星星|小动物|动物|治愈)",
    re.IGNORECASE,
)
_PREFETCH_HINT_PATTERNS = re.compile(
    r"(想听|要不要|可以|你想|我可以|要不要我|要不要听|我讲|给你讲|想不想|一起|继续|听听|聊聊)",
    re.IGNORECASE,
)
_PREFETCH_ENABLE = (os.getenv("VOLC_WORKFLOW_PREFETCH_ENABLE", "true") or "").strip().lower() in (
    "1",
    "true",
    "yes",
)
_PREFETCH_TTL_SECONDS = float(os.getenv("VOLC_WORKFLOW_PREFETCH_TTL", "120") or 120)


def _is_date_or_weekday_query(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    return re.search(r"(星期几|周几|礼拜几|几号|日期|今天|昨天|前天|明天|后天|大前天|大后天)", t) is not None


def _build_date_or_weekday_answer(text: str) -> str:
    from datetime import timedelta
    t = (text or "").strip()
    now = datetime.now()
    weekday_map = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    
    # 确定日期偏移
    offset_days = 0
    day_word = "今天"
    if "大前天" in t:
        offset_days = -3
        day_word = "大前天"
    elif "前天" in t:
        offset_days = -2
        day_word = "前天"
    elif "昨天" in t:
        offset_days = -1
        day_word = "昨天"
    elif "大后天" in t:
        offset_days = 3
        day_word = "大后天"
    elif "后天" in t:
        offset_days = 2
        day_word = "后天"
    elif "明天" in t:
        offset_days = 1
        day_word = "明天"
    
    target_date = now + timedelta(days=offset_days)
    weekday = weekday_map[target_date.weekday()]
    date_str = f"{target_date.month}月{target_date.day}号"

    wants_weekday = re.search(r"(星期几|周几|礼拜几)", t) is not None
    wants_date = re.search(r"(几号|日期)", t) is not None

    if wants_weekday and wants_date:
        return f"{day_word}是{date_str}，{weekday}。"
    if wants_date:
        return f"{day_word}是{date_str}。"
    if wants_weekday:
        return f"{day_word}是{weekday}。"
    # 默认返回日期和星期
    return f"{day_word}是{date_str}，{weekday}。"


def _decide_voice_strategy(user_text: str) -> str:
    text = (user_text or "").strip()
    if not text:
        return "direct"
    if _IDENTITY_PATTERNS.search(text):
        return "direct"
    if _TOOL_PATTERNS.search(text):
        return "workflow"
    if _FACT_PATTERNS.search(text) and len(text) > 6:
        return "workflow"
    if _SMALL_TALK_PATTERNS.search(text):
        return "direct"
    if len(text) <= 6:
        return "hybrid"
    return "hybrid"


def _must_workflow(user_text: str, user_id: str = "") -> bool:
    """
    真正的 Fast Router：使用混合策略判断是否必须进工作流。
    1. 关键词快速判断（0ms）
    2. Embedding 相似度匹配（~10ms，仅在关键词未命中时）
    设计原则：Fast Reply 是默认路径，Workflow 是例外路径。
    """
    return fast_router_service.must_workflow_hybrid(user_text)


def _should_skip_workflow_after_rule(user_text: str, rule_reply: str) -> bool:
    """
    判断规则命中后是否需要跳过工作流。
    返回 True 表示硬 return，不启动工作流。
    """
    text = (user_text or "").strip()
    
    # 1. 身份询问 → 规则回复已足够，不需要工作流补充
    if _IDENTITY_PATTERNS.search(text):
        return True
    
    # 2. 简单问候 → 规则回复已足够
    if re.search(r"^(你好|hello|hi|在吗|哈喽)$", text.lower()):
        return True
    
    # 3. 情绪表达（负向）→ 规则回复已足够（共情为主）
    if re.search(r"(难过|焦虑|崩溃|压力|烦|委屈|不开心|心累|难受|哭|痛苦|伤心|孤独)", text):
        return True
    
    # 4. 语气词/简单确认 → 规则回复已足够
    if re.search(r"^(嗯|哦|噢|额|呵|对|是的|好|好吧|行|行吧)$", text):
        return True
    
    # 5. 切换/重讲故事 → 规则回复后需要工作流生成新故事
    if re.search(r"(换一个|换个故事|不好听|换下|再换|讲别的|重讲)", text):
        return False  # 需要工作流
    
    # 6. 如果规则回复包含引导性问题（如"你想听...还是..."），需要等待用户回答，不启动工作流
    if _should_prefetch(rule_reply):
        return True
    
    # 默认：需要工作流补充
    return False


def _build_quick_reply_prompt(user_text: str) -> str:
    return f"请先用一句话简短回应并追问，控制在30字以内：{user_text}"


def _is_prefetch_acceptance(user_text: str) -> bool:
    text = (user_text or "").strip()
    if not text:
        return False
    return _PREFETCH_ACCEPT_PATTERNS.search(text) is not None


def _should_prefetch(reply_text: str) -> bool:
    if not reply_text:
        return False
    return _PREFETCH_HINT_PATTERNS.search(reply_text) is not None


def _build_prefetch_seed(reply_text: str) -> str:
    if re.search(r"(故事|讲|童话)", reply_text):
        return "好啊，讲个故事吧"
    if re.search(r"(听|听听|想听)", reply_text):
        return "好啊，我想听听"
    if re.search(r"(聊聊|聊一聊|聊)", reply_text):
        return "好啊，我们继续聊"
    if re.search(r"(练习|试试|做做)", reply_text):
        return "好啊，我们继续"
    return "好啊，继续吧"


def _build_prefetch_seeds(reply_text: str) -> Dict[str, str]:
    txt = (reply_text or "").strip()
    seeds: Dict[str, str] = {}
    if ("勇气" in txt) and ("温暖" in txt):
        seeds["勇气"] = "请直接开始讲一个关于勇气的短故事，80字以内。"
        seeds["温暖"] = "请直接开始讲一个很温暖的短故事，80字以内。"
        return seeds
    if ("星星" in txt) and ("小动物" in txt):
        seeds["星星"] = "请直接开始讲一个关于星星的温柔短故事，80字以内。"
        seeds["小动物"] = "请直接开始讲一个关于小动物的治愈短故事，80字以内。"
        return seeds
    if re.search(r"(故事|讲|童话)", txt):
        seeds["default"] = "请直接开始讲一个睡前小故事，80字以内。"
        return seeds
    seeds["default"] = _build_prefetch_seed(txt)
    return seeds


import random

def _rule_based_quick_reply(user_text: str) -> Optional[tuple[str, bool]]:
    """
    返回 (回复内容, 是否是强意图匹配)
    """
    t = (user_text or "").strip()
    if not t:
        return (random.choice(["我在呢，你说，我在听。", "怎么没声音啦？我在听哦。"]), False)
    
    # 1. 强意图：切换/重讲故事 (优先级最高，确保 0ms 逻辑相关性)
    if re.search(r"(换一个|换个故事|不好听|换下|再换|讲别的|重讲|不行|不对|不好看|不喜欢|跳过|下个|下一段|不要这个|换话|没意思|腻了|重新)", t):
        return (random.choice([
            "好的，没问题！那我们换一个更有意思的故事吧。",
            "收到！不喜欢这个呀？那咱们换个口味，听个不一样的。",
            "好哒，马上为你切换！这次讲个不一样的怎么样？",
            "哎呀，这个不合胃口吗？那心灯重新为你准备一个！",
            "明白啦，咱们不听这个了，换个更精彩的！"
        ]), True)
    
    # 2. 强意图：讲故事请求 (首句反问，触发 Prefetch)
    if re.search(r"(讲个故事|讲故事|说个故事|想听故事|再讲一个|故事书)", t):
        return (random.choice([
            "可以呀。你想听关于勇气的，还是温暖的故事？",
            "好哇，故事时刻到啦！你想听勇敢探险的，还是治愈系的？"
        ]), True)

    # 2.5 工具类/天气类问题：行动型快答
    if _TOOL_PATTERNS.search(t) or re.search(r"(天气|气温|下雨|晴|阴|风大|冷不冷|热不热)", t):
        return (random.choice([
            "我帮你看看最新情况，马上告诉你。",
            "收到，我查一下，马上回你。",
            "了解，我去看看怎么回事，稍等哈。"
        ]), True)

    # 2.6 日期/星期类事实问题：行动型快答
    if re.search(r"(星期几|周几|礼拜几|几号|日期|今天几号|今天星期)", t):
        return (random.choice([
            "我帮你看下今天是星期几，马上告诉你。",
            "收到，我查一下今天的日期和星期。",
            "了解，我去看看今天是几号，稍等哈。"
        ]), True)

    # 2.7 复杂/深度问题：思维型快答 (新增)
    if _COMPLEX_PATTERNS.search(t):
        return (random.choice([
            "这是一个很有深度的话题，容我想想。",
            "问得好，让我想一下怎么回答你比较好。",
            "这确实值得好好聊聊，我在快速思考中。",
            "收到，这个问题很有意思，我正在组织语言。"
        ]), True)
    
    # 3. 基础意图：问候
    if re.search(r"^(你好|hello|hi|在吗|哈喽)$", t) or (len(t) <= 2 and "你" in t):
        return (random.choice([
            "你好呀，我在的。今天感觉怎么样？",
            "嗨，我在呢。最近有什么开心的事想分享吗？"
        ]), True)
    
    # 5. 情绪共情 (负向情绪)
    if re.search(r"(难过|焦虑|崩溃|压力|烦|委屈|不开心|心累|难受|哭|痛苦|伤心|孤独)", t):
        return (random.choice([
            "听起来你现在心情不太好，抱抱你。愿意跟我多说说吗？",
            "这种感觉一定很难受吧，我在呢，慢慢说。",
            "别一个人扛着，心灯在这里陪你，想哭就哭出来吧。"
        ]), True)

    # 6. 积极/分享 (正向情绪) - 新增
    if _POSITIVE_PATTERNS.search(t):
         # 尝试提取上下文对象，使回复更自然
         # 例如：我昨天去公园看到了蓝色的花 -> 蓝色的花呀...
         match = re.search(r"(?:觉得|是|有|去|玩|买|吃|喝|看到)(?:了)?([^，。？！～~]+)", t)
         if match and len(match.group(1)) < 12:
             obj = match.group(1).strip()
             # 简单的去噪
             if obj.startswith("了"): obj = obj[1:]
             if obj.startswith("那种"): obj = obj.replace("那种", "", 1)
             
             return (random.choice([
                f"{obj}呀，那可真是不错呢！",
                f"哇，{obj}？听起来就很开心！",
                f"真好！{obj}一定很有趣吧。"
            ]), True)
         
         return (random.choice([
            "听起来心情很不错呀！发生什么好玩的事了？",
            "真好！隔着屏幕都感受到了你的开心。",
            "哇，听你这么说我也觉得很开心呢！"
        ]), True)
    
    # 7. 弱匹配/语气词
    if re.search(r"^(嗯|哦|噢|额|呵|对|是的|好|好吧|行|行吧)$", t):
        return (random.choice([
            "嗯嗯，你继续说，我在听。",
            "我知道了，你接着说吧。"
        ]), False)
    
    # 8. 智能回声与话题承接 (Smart Echo Fallback) - 优化版
    # 尝试提取 "看到xx", "去xx" 等具体行为对象
    # 优化：支持忽略"了"，并自动识别分享型陈述
    match = re.search(r"(?:看到|去|吃|喝|玩|买|有|是|觉得|玩过|吃过|看过)(?:了)?([^，。？！～~]+)", t)
    if match:
        keyword = match.group(1).strip()
        if keyword.startswith("了"): keyword = keyword[1:]
        if keyword.startswith("那种"): keyword = keyword.replace("那种", "", 1)

        # 过滤过短或过长的抓取
        if 1 < len(keyword) < 10:
             return (random.choice([
                f"{keyword}呀，那可真是不错呢！",
                f"哇，{keyword}？听起来很有趣，展开说说？",
                f"{keyword}... 好像很有意思，继续说？"
            ]), False)

    return (random.choice([
        "我在听呢，你说。",
        "嗯嗯，你说吧，我在听。",
        "我在的，请继续。"
    ]), False)


def _rule_based_prefetch_story(option_key: str, user_id: str) -> str:
    key = (option_key or "default").strip()
    if not key:
        key = "default"
    if "勇气" in key:
        return "从前有只小刺猬，总怕黑。那天它鼓起勇气，把一盏小灯挂在刺尖上，一步步走过夜路，发现黑夜其实并不可怕，它只是在等星星发光。这一路，它不仅照亮了自己，也温暖了身后的路人。"
    if "温暖" in key:
        return "从前有盏小路灯，每晚等晚归的人。它不问你为什么晚，只把光留在你脚边，慢慢照你回家。它说：每一个晚归的人，都有一个值得奔向的港湾，而我负责守护你直到那一刻。"
    if "星星" in key:
        return "有颗小星星总觉得自己不够亮。后来它学会把光撒给需要的人，发现当它照亮别人时，自己也变得更加明亮。原来温柔不是照亮全世界，而是照亮需要你的那个人。"
    if "小动物" in key or "动物" in key:
        return "小兔子心里发慌时，会把耳朵贴在草地上听风。风说：慢一点，你已经很努力了。这片草原上的每一根小草，都在为你加油。别怕，你从来不是孤单一人。"
    return "从前有个小灯笼，夜里总替你照一小段路。它说：别急，路要一步步走。只要心里还有光，就没有到不了的远方。我会一直陪着你，直到看到黎明的曙光。"

def _maybe_start_prefetch(reply_text: str, history: List[Dict[str, str]]) -> None:
    if not _PREFETCH_ENABLE:
        return
    
    # 清理旧候选
    session.prefetch_candidates.clear()
    
    # 1. 规则预生成优先 (Story Prefetch)
    seeds = {}
    if _should_prefetch(reply_text):
        seeds = _build_prefetch_seeds(reply_text)
        # 如果命中故事选项，立即使用本地固定故事填充，确保 0ms 播放
        if "勇气" in seeds or "温暖" in seeds or "星星" in seeds or "小动物" in seeds:
            for key in seeds.keys():
                session.prefetch_candidates[key] = _rule_based_prefetch_story(key, session.target_user_id)
            session.prefetch_created_at = time.time()
            print(f" keys={list(session.prefetch_candidates.keys())}")
            # 如果是具体故事预生成，不再走 LLM 预测以节省资源
            return

    # 2. 如果没有故事规则，启动 LLM 动态预测任务
    asyncio.create_task(_generate_prefetch(seeds, history))

@dataclass(frozen=True)
class VolcCredentials:
    access_key_id: str
    secret_key: str


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _signing_key(secret_key: str, short_date: str, region: str, service: str) -> bytes:
    k_date = _hmac_sha256(secret_key.encode("utf-8"), short_date)
    k_region = hmac.new(k_date, region.encode("utf-8"), hashlib.sha256).digest()
    k_service = hmac.new(k_region, service.encode("utf-8"), hashlib.sha256).digest()
    k_signing = hmac.new(k_service, b"request", hashlib.sha256).digest()
    return k_signing


def _canonical_query(params: Dict[str, str]) -> str:
    from urllib.parse import quote

    items = sorted((k, v) for k, v in params.items() if v is not None)
    return "&".join(f"{quote(str(k), safe='-_.~')}={quote(str(v), safe='-_.~')}" for k, v in items)


def _canonical_headers(headers: Dict[str, str], signed_header_names: list[str]) -> str:
    lower = {k.lower().strip(): " ".join(v.strip().split()) for k, v in headers.items()}
    lines = []
    for name in signed_header_names:
        lines.append(f"{name}:{lower.get(name, '')}")
    return "\n".join(lines)


def _v4_sign_headers(
    *,
    credentials: VolcCredentials,
    region: str,
    service: str,
    method: str,
    host: str,
    path: str,
    query: Dict[str, str],
    body: bytes,
) -> Dict[str, str]:
    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    short_date = now.strftime("%Y%m%d")

    payload_hash = _sha256_hex(body)

    headers = {
        "Host": host,
        "Content-Type": "application/json",
        "X-Date": amz_date,
        "X-Content-Sha256": payload_hash,
    }

    signed_headers = ["content-type", "host", "x-content-sha256", "x-date"]
    canonical_headers = _canonical_headers(headers, signed_headers) + "\n"

    canonical_request = "\n".join(
        [
            method.upper(),
            path,
            _canonical_query(query),
            canonical_headers,
            ";".join(signed_headers),
            payload_hash,
        ]
    )

    credential_scope = f"{short_date}/{region}/{service}/request"
    string_to_sign = "\n".join(
        [
            "HMAC-SHA256",
            amz_date,
            credential_scope,
            _sha256_hex(canonical_request.encode("utf-8")),
        ]
    )

    k_signing = _signing_key(credentials.secret_key, short_date, region, service)
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    authorization = (
        "HMAC-SHA256 "
        f"Credential={credentials.access_key_id}/{credential_scope}, "
        f"SignedHeaders={';'.join(signed_headers)}, "
        f"Signature={signature}"
    )

    return {
        "Content-Type": headers["Content-Type"],
        "Host": headers["Host"],
        "X-Date": headers["X-Date"],
        "X-Content-Sha256": headers["X-Content-Sha256"],
        "Authorization": authorization,
    }


async def _call_rtc_openapi(action: str, version: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if not settings.VOLC_ACCESS_KEY_ID or not settings.VOLC_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Volc credential missing: VOLC_ACCESS_KEY_ID/VOLC_SECRET_KEY")

    region = settings.VOLC_REGION or "cn-north-1"
    service = "rtc"
    host = "rtc.volcengineapi.com"

    query = {"Action": action, "Version": version}
    url = f"https://{host}"
    path = "/"

    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    signed = _v4_sign_headers(
        credentials=VolcCredentials(settings.VOLC_ACCESS_KEY_ID, settings.VOLC_SECRET_KEY),
        region=region,
        service=service,
        method="POST",
        host=host,
        path=path,
        query=query,
        body=body_bytes,
    )

    async with httpx.AsyncClient(timeout=20.0, trust_env=False) as client:
        resp = await client.post(url, params=query, headers=signed, content=body_bytes)

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(status_code=502, detail=f"Volc OpenAPI invalid response: {resp.status_code}: {resp.text}")

    if resp.status_code >= 400:
        raise HTTPException(status_code=502, detail=data)

    if isinstance(data, dict):
        meta = data.get("ResponseMetadata")
        if isinstance(meta, dict) and meta.get("Error"):
            raise HTTPException(status_code=502, detail=data)

    return data


@lru_cache(maxsize=8)
def _get_viking_collection_by_apikey(
    *,
    host: str,
    region: str,
    scheme: str,
    api_key: str,
    collection_name: str,
    project_name: str,
):
    from vikingdb import APIKey
    from vikingdb.memory import VikingMem

    client = VikingMem(
        host=host,
        region=region,
        auth=APIKey(api_key=api_key),
        scheme=scheme,
    )
    return client.get_collection(collection_name=collection_name, project_name=project_name)


async def _call_viking_memory_api(path: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if not settings.VOLC_ACCESS_KEY_ID or not settings.VOLC_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Volc credential missing: VOLC_ACCESS_KEY_ID/VOLC_SECRET_KEY")
    if not settings.VOLC_VIKING_DOMAIN:
        raise HTTPException(status_code=500, detail="Viking domain missing: VOLC_VIKING_DOMAIN")

    region = settings.VOLC_VIKING_REGION or "cn-north-1"
    service = settings.VOLC_VIKING_SERVICE or "air"
    host = settings.VOLC_VIKING_DOMAIN

    body_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    signed = _v4_sign_headers(
        credentials=VolcCredentials(settings.VOLC_ACCESS_KEY_ID, settings.VOLC_SECRET_KEY),
        region=region,
        service=service,
        method="POST",
        host=host,
        path=path,
        query={},
        body=body_bytes,
    )

    url = f"https://{host}{path}"
    async with httpx.AsyncClient(timeout=20.0, trust_env=False) as client:
        resp = await client.post(url, headers=signed, content=body_bytes)

    try:
        data = resp.json()
    except Exception:
        raise HTTPException(status_code=502, detail=f"Viking invalid response: {resp.status_code}: {resp.text}")

    return data


class StartVoiceChatRequest(BaseModel):
    app_id: str = Field(..., description="火山 RTC AppId")
    room_id: str = Field(..., description="房间 ID")
    target_user_id: str = Field(..., description="与智能体对话的用户 ID（你的 userId）")

    call_logic: Optional[str] = Field(
        default=None,
        description="通话逻辑：realtime（端到端）/traditional（三端合一）/workflow（工作流编排）",
    )

    use_traditional_voice: bool = Field(default=False, description="是否启用三端合一（ASR+LLM+TTS）")

    agent_user_id: str = Field(default="ai_bot", description="智能体在房间内的 userId")
    welcome_message: Optional[str] = Field(default=None, description="欢迎语")

    asr_provider_app_id: Optional[str] = Field(default=None, description="ASR AppId（豆包语音控制台）")
    asr_api_resource_id: Optional[str] = Field(default=None, description="ASR ApiResourceId")

    tts_resource_id: Optional[str] = Field(default=None, description="TTS ResourceId")
    tts_voice_type: Optional[str] = Field(default=None, description="TTS 音色（默认使用 .env 中的配置）")

    use_official_demo_tts_params: bool = Field(default=False, description="传统模式下是否使用官方无代码 Demo 的 TTS ProviderParams 结构")

    enable_s2s: bool = Field(default=True, description="是否启用豆包端到端实时语音大模型")
    s2s_output_mode: Optional[int] = Field(default=None, description="S2S 输出模式：0 纯端到端；1 混合编排")


class StartVoiceChatResponse(BaseModel):
    task_id: str
    raw: Dict[str, Any]


class GenericResponse(BaseModel):
    ok: bool
    raw: Dict[str, Any]


class InterruptRequest(BaseModel):
    app_id: str
    room_id: str
    task_id: str


class ActivityPingRequest(BaseModel):
    app_id: str
    room_id: str
    task_id: str
    role: str = Field(default="user")
    active_seconds: Optional[float] = None


class ExternalTTSRequest(BaseModel):
    app_id: str
    room_id: str
    task_id: str
    message: str = Field(..., description="要播报的文本（<=200字）")
    interrupt_mode: int = Field(default=1, description="播报优先级：1/2/3")


class StopRequest(BaseModel):
    app_id: str
    room_id: str
    task_id: str


class TaskStatusRequest(BaseModel):
    app_id: str
    room_id: str
    task_id: str


class MemoryMessage(BaseModel):
    role: str
    content: str


class AddMemorySessionRequest(BaseModel):
    user_id: str
    assistant_id: str = Field(default="ai_bot")
    session_id: Optional[str] = None
    messages: list[MemoryMessage]


class VoiceChatCallback(BaseModel):
    payload: Dict[str, Any]


@router.get("/debug/last_request")
async def get_last_request():
    return _last_ai_request


@router.get("/debug/last_response")
async def get_last_response():
    return _last_ai_response


@router.get("/debug/last_callback")
async def get_last_callback():
    return _last_voicechat_callback


@router.post("/callback/voicechat", response_model=Dict[str, Any])
async def voicechat_callback(request: Request):
    """接收火山实时对话式 AI 的任务状态/转写/错误回调"""
    global _last_voicechat_callback
    raw_body = await request.body()
    body_bytes = raw_body
    payload: Dict[str, Any] = {}
    encoding = (request.headers.get("content-encoding") or "").lower()
    if body_bytes and encoding == "gzip":
        try:
            body_bytes = gzip.decompress(body_bytes)
        except Exception:
            body_bytes = raw_body

    if body_bytes:
        try:
            payload = json.loads(body_bytes.decode("utf-8"))
        except Exception:
            payload = {}

    decoded_message: Optional[Dict[str, Any]] = None
    if payload and isinstance(payload.get("message"), str):
        message_text = payload.get("message") or ""
        # 自动探测并解码 Base64 格式的 message
        if payload.get("binary") is True or (len(message_text) > 20 and "=" in message_text):
            try:
                import base64
                message_bytes = base64.b64decode(message_text)
                # 寻找 JSON 起始位置，跳过可能的二进制头
                start = message_bytes.find(b"{")
                end = message_bytes.rfind(b"}")
                if start != -1 and end != -1 and end > start:
                    message_bytes = message_bytes[start : end + 1]
                message_text = message_bytes.decode("utf-8", errors="ignore")
            except Exception:
                pass

        if message_text:
            try:
                decoded_message = json.loads(message_text)
            except Exception:
                # 针对工作流 500 错误输出的 HTML 乱码进行清理，只显示核心错误
                if "<!DOCTYPE HTML>" in message_text:
                    print(" [Workflow] Received HTML Error response (500), skipping JSON decode.")
                    decoded_message = {"error": "Internal Server Error (HTML)", "raw_hint": message_text[:100]}
                elif message_text.strip():
                    decoded_message = {"text": message_text.strip()}

    _last_voicechat_callback = {
        "payload": payload,
        "decoded_message": decoded_message,
        "raw_body": body_bytes.decode("utf-8", errors="ignore"),
        "raw_body_len": len(body_bytes or b""),
        "content_encoding": encoding,
        "headers": dict(request.headers),
    }

    effective_payload = decoded_message or payload
    event_type = (
        effective_payload.get("event_type")
        or effective_payload.get("EventType")
        or effective_payload.get("event")
    )

    data = effective_payload.get("data") or effective_payload.get("Data") or effective_payload
    if isinstance(data, list):
        data = data[0] if data else {}
    if not isinstance(data, dict):
        data = {}

    task_id = (
        data.get("task_id")
        or data.get("TaskId")
        or effective_payload.get("task_id")
        or effective_payload.get("TaskId")
    )

    # 兼容无 event_type 的回调结构
    if not event_type:
        # 检查 Function Calling 回调（Type 字段）
        message_type = data.get("Type")
        if message_type in ("information", "tool_calls"):
            event_type = message_type
        elif any(k in data for k in ("text", "Text")):
            event_type = "Transcript"
        elif isinstance(data.get("Stage"), dict):
            event_type = "Stage"

    # 部分转写事件缺少 task_id，尝试按 user_id 匹配最近会话
    if not task_id:
        user_id = data.get("userId") or data.get("UserID") or data.get("user_id")
        if user_id:
            matched = None
            for sid, s in _active_sessions.items():
                if s.target_user_id == user_id or s.agent_user_id == user_id:
                    if not matched or s.start_time > matched.start_time:
                        matched = s
            if matched:
                task_id = matched.task_id

    if not payload:
        print(" RTC Callback payload 为空或不可解析")
        print(f"headers={dict(request.headers)}")
        print(f"raw_len={len(body_bytes or b'')}")
        print(f"raw_body={body_bytes.decode('utf-8', errors='ignore')[:500]}")

    # 调试日志：打印所有回调事件类型和关键数据
    print(f"RTC Callback Event={event_type}, TaskID={task_id}, Data={json.dumps(data, ensure_ascii=False)}")
    
    # 检查是否为 Function Calling 回调（Type 字段为 information 或 tool_calls）
    message_type = data.get("Type")
    if message_type in ("information", "tool_calls"):
        print(f" [Function Calling] Detected message type: {message_type}")
        
        # 尝试通过 RoomID 匹配会话（Function Calling 回调的 TaskID 可能不一致）
        room_id = data.get("RoomID") or data.get("RoomId")
        app_id = data.get("AppID") or data.get("AppId")
        
        matched_session = None
        if room_id:
            latest_start = 0.0
            for sid, s in _active_sessions.items():
                if s.room_id == room_id and (not app_id or s.app_id == app_id):
                    if s.start_time >= latest_start:
                        latest_start = s.start_time
                        matched_session = s
                        task_id = sid
            if matched_session:
                print(f" [Function Calling] Matched session by RoomID: {room_id}, TaskID: {task_id}")
        
        if not matched_session:
            print(f" [Function Calling] No active session found for RoomID: {room_id}")
            return {"ok": True}
    elif not task_id or task_id not in _active_sessions:
        return {"ok": True}
        
    session = _active_sessions[task_id]

    async def _send_external_tts_text(message: str, interrupt_mode: int = 1):
        if not message:
            return
        if int(interrupt_mode) not in (1, 2, 3):
            interrupt_mode = 1

        body = {
            "AppId": session.app_id,
            "RoomId": session.room_id,
            "TaskId": session.task_id,
            "Command": "ExternalTextToSpeech",
            "Message": message,
            "InterruptMode": int(interrupt_mode),
        }
        raw = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
        now = time.time()
        session.ai_speaking_until = max(session.ai_speaking_until, now + _estimate_tts_seconds(message))
        session.silence_count = 0
        session.next_prompt_time = max(session.next_prompt_time, now + 3)
        return raw

    def _normalize_role(role_raw: str) -> str:
        role = (role_raw or "").strip().lower()
        if role in ("assistant", "ai", "bot"):
            return "assistant"
        if role in ("user", "human"):
            return "user"
        return role

    def _build_history(limit: int = 20) -> List[Dict[str, str]]:
        """构建对话历史，默认取最近20轮"""
        history: List[Dict[str, str]] = []
        for m in session.transcripts[-limit:]:
            if not isinstance(m, dict):
                continue
            r = _normalize_role(str(m.get("role") or ""))
            c = str(m.get("content") or "").strip()
            if r in ("user", "assistant") and c:
                history.append({"role": r, "content": c})
        # 调试日志：确认历史构建
        if history:
            print(f" [History] Built {len(history)} turns from {len(session.transcripts)} transcripts")
        return history

    def _clear_prefetch(reason: str) -> None:
        if session.prefetch_text or session.prefetch_inflight:
            print(f" [prefetch clear] reason={reason}")
        session.prefetch_text = ""
        session.prefetch_created_at = 0.0
        session.prefetch_inflight = False
        session.prefetch_seed = ""

    def _prefetch_is_valid() -> bool:
        if not session.prefetch_text:
            return False
        if session.prefetch_created_at <= 0:
            _clear_prefetch("invalid")
            return False
        if time.time() - session.prefetch_created_at > _PREFETCH_TTL_SECONDS:
            _clear_prefetch("expired")
            return False
        return True

    async def _generate_prefetch(seed_dict: Dict[str, str], history: List[Dict[str, str]]) -> None:
        session.prefetch_inflight = True
        try:
            from app.services.chat_service import chat_service
            # 如果没有种子，说明是动态预测模式
            if not seed_dict:
                last_ai_msg = session.transcripts[-1]["content"] if session.transcripts and session.transcripts[-1]["role"] == "assistant" else ""
                if last_ai_msg:
                    print(f" [Prefetch] Predicting next user moves based on: '{last_ai_msg[:20]}...'")
                    predictions = await chat_service.predict_user_responses(ai_last_message=last_ai_msg, history=history)
                    if predictions:
                        for user_pred, ai_resp in predictions.items():
                            session.prefetch_candidates[user_pred] = ai_resp
                session.prefetch_created_at = time.time()
                if session.prefetch_candidates:
                    print(f" [Prefetch Prediction Ready] keys={list(session.prefetch_candidates.keys())}")
                return

            # 原有的基于种子的生成逻辑
            for key, seed in seed_dict.items():
                if not session.is_active: break
                reply = await chat_service.generate_fast_voice_reply(
                    user_id=session.target_user_id,
                    user_message=seed,
                    history=history,
                )
                if reply:
                    session.prefetch_candidates[key] = reply.strip()
            session.prefetch_created_at = time.time()
            print(f" [prefetch ready] candidates={list(session.prefetch_candidates.keys())}")
        except Exception as e:
            print(f" [prefetch failed] {e}")
        finally:
            session.prefetch_inflight = False

    def _maybe_start_prefetch(reply_text: str, history: List[Dict[str, str]]) -> None:
        if not _PREFETCH_ENABLE:
            return
        
        # 1. 首先尝试基于规则的种子生成（针对特定关键词如“讲故事”）
        seeds = {}
        if _should_prefetch(reply_text):
            seeds = _build_prefetch_seeds(reply_text)
        
        # 无论是否有种子，都清理旧候选并启动生成任务
        # 如果 seeds 为空，_generate_prefetch 会自动进入“动态预测”模式
        session.prefetch_candidates.clear()
        asyncio.create_task(_generate_prefetch(seeds, history))

    async def _send_and_record(
        text: str,
        *,
        interrupt_mode: int = 1,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        reply_text = (text or "").strip()
        if not reply_text:
            return
        if len(reply_text) > 200:
            reply_text = reply_text[:200].rstrip() + "…"
        
        await _send_external_tts_text(reply_text, interrupt_mode)
        session.transcripts.append({"role": "assistant", "content": reply_text})
        
        if history is not None:
            _maybe_start_prefetch(reply_text, history)

    async def _workflow_maybe_reply():
        try:
            # 移除人为延迟，尽可能快地拦截 RTC LLM
            # await asyncio.sleep(0.5) 
            
            if task_id not in _active_sessions:
                return

            if not session.is_active:
                return
            if session.call_logic != "workflow":
                return

            # now = time.time()
            # if now - session.last_user_utterance_at < 0.5:
            #    return
            
            if session.last_user_utterance_at <= session.last_processed_user_utterance_at:
                return

            user_text = (session.last_user_utterance or "").strip()
            if not user_text:
                return

            session.last_processed_user_utterance_at = session.last_user_utterance_at

            # === 引导式对话优先处理 ===
            # 如果存在活跃的引导任务，直接继续该任务，不走 LLM 决策
            if session.guided_task_id:
                print(f"🔄 [Guided Task] Continuing active task: {session.guided_task_id}")
                try:
                    import httpx
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        response = await client.post(
                            "http://localhost:8080/api/fc/continue_guided_task",
                            json={
                                "task_id": session.guided_task_id,
                                "user_input": user_text
                            }
                        )
                        if response.status_code == 200:
                            result = response.json()
                            if result.get("success") and result.get("data"):
                                data = result["data"]
                                
                                # 如果任务完成，清除 guided_task_id
                                if data.get("completed"):
                                    print(f"✅ [Guided Task] Task completed: {session.guided_task_id}")
                                    session.guided_task_id = None
                                    summary = data.get("summary", "")
                                    if summary:
                                        await _send_and_record(summary, interrupt_mode=1, history=_build_history())
                                else:
                                    # 继续引导，播放下一个问题
                                    next_question = data.get("question", "")
                                    if next_question:
                                        print(f"🔊 [Guided Task] Playing next question: {next_question[:50]}...")
                                        await _send_and_record(next_question, interrupt_mode=1, history=_build_history())
                                
                                return  # 处理完成，直接返回
                        else:
                            print(f"❌ [Guided Task] Continue failed: {response.status_code}")
                            session.guided_task_id = None  # 清除失败的任务
                except Exception as e:
                    print(f"❌ [Guided Task] Continue error: {e}")
                    import traceback
                    traceback.print_exc()
                    session.guided_task_id = None  # 清除出错的任务

            # === 手动 Function Calling 检测 ===
            # 检测情绪关键词，手动触发心理陪伴 Function Calling
            emotion_keywords = {
                "焦虑": ["焦虑", "紧张", "担心", "害怕", "恐惧"],
                "抑郁": ["抑郁", "难过", "悲伤", "沮丧", "低落", "郁闷"],
                "压力": ["压力", "压迫", "喘不过气"],
                "愤怒": ["愤怒", "生气", "气愤", "恼火"],
                "孤独": ["孤独", "寂寞", "孤单", "无助"]
            }
            
            detected_emotion = None
            for emotion, keywords in emotion_keywords.items():
                if any(kw in user_text for kw in keywords):
                    detected_emotion = emotion
                    break
            
            if detected_emotion:
                print(f"🎯 [Emotion Detected] {detected_emotion} in '{user_text}'")
            # --- 嵌套函数定义开始 ---
            # 1. 后台长答/工作流逻辑 (支持：过渡语 + 流式句子起播)
            async def _execute_long_reply(mark_at: float):
                try:
                    t_wf_start = time.perf_counter()
                    first_chunk = True

                    # 可取消的“上下文过渡语”：只在工作流首句未及时到来时播一次
                    first_sentence_event = asyncio.Event()

                    async def _maybe_send_bridging() -> None:
                        try:
                            # 避免同一轮重复播报
                            if session.bridging_sent_for_utterance_at == mark_at:
                                return

                            # 本轮已命中强规则快答（已播报），不要再生成过渡语
                            if session.rule_hit:
                                return

                            # 等待一个很小的窗口，若首句很快到就不播
                            await asyncio.sleep(0.25)
                            if first_sentence_event.is_set() or (not session.is_active):
                                return

                            # v2.5 优化：三级过渡语策略
                            # 1. 优先尝试静态规则过渡语（0ms延迟）
                            bridging = _get_static_bridging_phrase(user_text)
                            
                            # 2. 静态规则未命中时，使用动态过渡语生成（< 500ms）
                            if not bridging:
                                try:
                                    bridging = await chat_service.generate_bridging_phrase(
                                        user_message=user_text,
                                        timeout=0.6  # 600ms 硬超时
                                    )
                                except Exception as e:
                                    print(f"⚠️ [Dynamic bridging failed] {e}")
                                    bridging = None
                            
                            # 3. 动态生成也失败时，使用通用过渡语
                            if not bridging:
                                import random
                                bridging = random.choice([
                                    "好的，让我想想...",
                                    "嗯，我来看看...",
                                    "稍等，我想一下...",
                                    "好，我帮你看看..."
                                ])

                            bridging = (bridging or "").strip()
                            if not bridging:
                                return

                            # 再次检查首句是否已到
                            if first_sentence_event.is_set() or (not session.is_active):
                                return

                            # 防止抢戏：限制过渡语长度
                            if len(bridging) > 25:
                                bridging = bridging[:25].rstrip() + "…"
                            session.bridging_sent_for_utterance_at = mark_at
                            await _send_and_record(bridging, interrupt_mode=1)
                            print(f"🌉 [Bridging Sent] '{bridging}'")
                        except asyncio.CancelledError:
                            return
                        except Exception as e:
                            print(f"❌ [bridging failed] {e}")

                    bridging_task = asyncio.create_task(_maybe_send_bridging())

                    from app.services.skill_manager import skill_manager
                    async for sentence in skill_manager.run_local_workflow_stream(
                        user_id=session.target_user_id,
                        text=user_text,
                        history=history,
                        app_mode=session.app_mode,  # 传入 App 模式
                    ):
                        if not session.is_active:
                            break
                        
                        # 默认排队播放
                        current_interrupt_mode = 2

                        if first_chunk:
                            first_sentence_event.set()
                            
                            # 关键修复：如果过渡语没发出去（说明生成很快），第一句必须强制打断 RTC LLM
                            # 否则它会排在 RTC LLM 的回复后面播放
                            if session.bridging_sent_for_utterance_at != mark_at:
                                current_interrupt_mode = 1
                                print("⚡ [Workflow] Fast response generated, forcing INTERRUPT on first chunk.")

                            if bridging_task and not bridging_task.done():
                                bridging_task.cancel()
                            t_first_packet = (time.perf_counter() - t_wf_start) * 1000
                            print(f" [Latency Trace] Workflow Streaming First Sentence: {t_first_packet:.2f}ms")
                            first_chunk = False

                        await _send_and_record(sentence, interrupt_mode=current_interrupt_mode)

                    if first_chunk:
                        first_sentence_event.set()
                        if bridging_task and not bridging_task.done():
                            bridging_task.cancel()

                        if session.rule_hit:
                            print(" [Fallback] Rule already hit, skipping sync fallback for empty stream.")
                            return

                        print(" [Fallback] Stream returned no content, trying sync fallback.")
                        reply_long = await chat_service.generate_fast_voice_reply(
                            user_id=session.target_user_id,
                            user_message=user_text,
                            history=history,
                        )
                        if reply_long:
                            await _send_and_record(reply_long, interrupt_mode=2, history=history)

                    t_wf_total = (time.perf_counter() - t_wf_start) * 1000
                    print(f" [Latency Trace] Workflow Streaming Finished. Total Cost: {t_wf_total:.2f}ms")

                except Exception as e:
                    print(f" [long reply failed] {e}")
                    import traceback
                    traceback.print_exc()

            # ========== Fast Router 分流 ==========
            res = _rule_based_quick_reply(user_text)
            session.rule_hit = False
            
            # 1. 强规则命中：立即回复，可能需要后续工作流
            if res:
                rule_reply, is_strong = res
                if is_strong:
                    session.rule_hit = True
                    await _send_and_record(rule_reply, interrupt_mode=1, history=history)
                    if _should_skip_workflow_after_rule(user_text, rule_reply):
                        return
                    if _should_prefetch(rule_reply):
                        return
                    if _must_workflow(user_text):
                        asyncio.create_task(_execute_long_reply(session.last_processed_user_utterance_at))
                    return
            
            # 2. 无规则命中：判断走工作流还是 FastLLM
            if _must_workflow(user_text):
                print(f" [Router] Workflow Match: '{user_text[:20]}...' -> Interrupting RTC LLM")
                # 命中工作流：启动长回复任务（内部发出的 TTS 会带有 Interrupt 标志，自动打断 RTC LLM 的抢答）
                asyncio.create_task(_execute_long_reply(session.last_processed_user_utterance_at))
            else:
                print(f" [Router] General Chat: '{user_text[:20]}...' -> Delegating to RTC LLM (Zero Latency)")
                # 未命中工作流：直接返回，让 RTC 服务器端配置的 LLM (ArkV3) 自动回复
                # 这样可以获得极致的响应速度 (~300ms)，无需后端 Python 转发
                return

        except Exception as e:
            print(f" [workflow reply failed] {e}")

    # 1. 处理转写内容
    if event_type == "Transcript":
        role = data.get("user_role") or data.get("Role")
        user_id = data.get("userId") or data.get("UserID") or data.get("user_id")
        if not role and user_id and task_id in _active_sessions:
            if user_id == session.target_user_id:
                role = "user"
            elif user_id == session.agent_user_id:
                role = "assistant"
        role = role or "unknown"

        content = data.get("text") or data.get("Text") or ""
        
        # workflow/oral 模式下，assistant 的内容由后端主动 TTS（_send_and_record/_send_external_tts_text）驱动。
        # RTC 会再回调 ai_bot 的 Transcript；即便做相邻去重，也会因句子切分/时序不同而重复写入。
        # 因此：workflow/oral + ai_bot 转写一律不写入 transcripts，避免二次回复/历史污染。
        if session.call_logic in ("workflow", "oral") and role.lower() == "assistant" and user_id == session.agent_user_id:
            now = time.time()
            session.last_user_active_time = now
            session.silence_count = 0
            session.next_prompt_time = max(session.next_prompt_time, now + 1)
            
            # 口语陪练模式：记录到 transcripts 用于 LLM Analysis
            if session.call_logic == "oral":
                session.transcripts.append({"role": role, "content": content})
            
            print(f" [Oral/Workflow] 跳过 RTC LLM 的 Transcript: '{content[:50]}...'")
            return {"ok": True}

        session.transcripts.append({"role": role, "content": content})
        now = time.time()
        if role.lower() == "user":
            session.last_user_active_time = now
            session.silence_count = 0
            session.next_prompt_time = max(session.next_prompt_time, now + 1)

            # 记录用户说话结束（粗略标记为转写到来）
            session.last_user_transcript_at = now
            session.traditional_latency_recorded = False

            # === 口语陪练模式：触发 AgentC 评测 ===
            if session.call_logic == "oral":
                user_text = content.strip()
                is_final = data.get("paragraph", False)
                
                if is_final and user_text:
                    # 检测是否为英文（简单判断：包含英文字母且英文字母占比 > 50%）
                    import re
                    english_chars = len(re.findall(r'[a-zA-Z]', user_text))
                    total_chars = len(re.sub(r'\s', '', user_text))
                    is_english = english_chars > 0 and (english_chars / max(total_chars, 1)) > 0.5
                    
                    if is_english:
                        print(f" [Oral Practice] User said (English): {user_text}")
                    else:
                        print(f" [Oral Practice] User said (Chinese): {user_text}")
                    
                    # 口语陪练：实时标记用户跟读（在 Transcript 回调中标记，避免 next_word 竞态）
                    # 判断条件：英文发言 或 纯数字发言（ASR 可能把 Eight→8）
                    import re as _re
                    is_digit_utterance = bool(_re.fullmatch(r'\d+\.?', user_text.strip()))
                    if (is_english or is_digit_utterance) and session.teaching_words:
                        # 优先确认 last_taught_word（解决竞态：next_word 推进 index 后 Transcript 才到达）
                        confirm_word = ""
                        if session.last_taught_word:
                            if session.last_taught_word not in session.words_confirmed:
                                confirm_word = session.last_taught_word
                            # last_taught_word 已被确认过（next_word 兜底确认），跳过不要确认新单词
                            session.last_taught_word = ""
                        elif session.current_word_index < len(session.teaching_words):
                            cw = session.teaching_words[session.current_word_index].get('content', '')
                            if cw and cw not in session.words_confirmed:
                                confirm_word = cw
                        
                        if confirm_word:
                            session.words_confirmed.append(confirm_word)
                            print(f"✅ [Oral Confirm] 用户跟读确认: '{user_text}' → 记录 '{confirm_word}'")
                        else:
                            print(f" [Oral Monitor] 用户说 '{user_text}'，无待确认单词")
                    
                    # 口语陪练：递增当前单词尝试次数，3次后自动跳到下一个
                    if session.teaching_words and session.current_word_index < len(session.teaching_words):
                        session.word_attempt_count += 1
                        cur_word_content = session.teaching_words[session.current_word_index].get('content', '')
                        print(f"📊 [Oral Attempt] '{cur_word_content}' 尝试第 {session.word_attempt_count}/3 次")
                        
                        if session.word_attempt_count >= 3:
                            print(f"⚠️ [Oral Auto-Skip] '{cur_word_content}' 已尝试3次，自动跳到下一个")
                            asyncio.create_task(
                                _oral_auto_advance(session, cur_word_content)
                            )
                else:
                    print(f" [Oral Practice] User said (Chinese): {user_text}")
            
            # === 双 Agent 模式：智能触发 AgentB 分析 ===
            elif session.call_logic == "dual_agent":
                user_text = content.strip()
                # RTC 回调中，paragraph=true 表示一句话说完了（ASR Final）
                is_final = data.get("paragraph", False)

                if is_final and user_text:
                    # 智能触发条件：情绪词 或 字数 > 8
                    emotion_keywords = ["焦虑", "紧张", "担心", "害怕", "恐惧", "抑郁", "难过",
                                       "悲伤", "沮丧", "低落", "郁闷", "压力", "愤怒", "生气",
                                       "孤独", "寂寞", "无助", "绝望", "痛苦", "崩溃", "累",
                                       "自杀", "自残", "不想活", "活着没意义", "结束生命"]
                    has_emotion = any(kw in user_text for kw in emotion_keywords)
                    is_long_enough = len(user_text) > 8
                    if has_emotion or is_long_enough:
                        print(f"🔵 [Dual Agent] Triggered: {user_text[:30]}...")
                        asyncio.create_task(
                            _trigger_agent_b_and_update_context(
                                task_id=task_id,
                                session=session,
                                user_text=user_text
                            )
                        )
                
                if _is_date_or_weekday_query(user_text):
                    session.prefetch_candidates.clear()
                    session.last_processed_user_utterance_at = now
                    history = _build_history()
                    reply_text = _build_date_or_weekday_answer(user_text)
                    asyncio.create_task(_send_and_record(reply_text, interrupt_mode=1, history=history))
                    return {"ok": True}
                
                # 预生成命中检测（多候选）
                if _PREFETCH_ENABLE and session.prefetch_candidates:
                    matched_key = None
                    for key in session.prefetch_candidates:
                        if key in user_text:
                            matched_key = key
                            break
                    
                    if not matched_key and _is_prefetch_acceptance(user_text):
                        matched_key = "default" if "default" in session.prefetch_candidates else list(session.prefetch_candidates.keys())[0]

                    if matched_key and matched_key in session.prefetch_candidates:
                        prefetch_reply = session.prefetch_candidates[matched_key]
                        print(f"🎯 [Prefetch Hit] key={matched_key}")
                        session.prefetch_candidates.clear()
                        session.last_processed_user_utterance_at = now
                        history = _build_history()
                        asyncio.create_task(_send_and_record(prefetch_reply, interrupt_mode=1, history=history))
                        return {"ok": True}
                    
                    # 未命中逻辑：清理以便重新生成
                    if not _is_prefetch_acceptance(user_text):
                        session.prefetch_candidates.clear()
                
                asyncio.create_task(_workflow_maybe_reply())
        elif role.lower() in ("assistant", "bot", "ai"):
            session.ai_speaking_until = max(session.ai_speaking_until, now)
            session.silence_count = 0
            session.next_prompt_time = max(session.next_prompt_time, now + 1)
            
            # 三端合一（传统模式）下，收到 AI 转写代表响应已产生
            if not session.traditional_latency_recorded:
                if session.last_user_transcript_at > 0:
                    latency = (now - session.last_user_transcript_at) * 1000
                    print(f"⏱️ [Latency Trace] {session.call_logic.upper()} Mode S2S Transcript Latency: {latency:.2f}ms")
                    session.traditional_latency_recorded = True

        # 只打印用户转写（双 Agent 模式）
        if role.lower() == "user" and session.call_logic == "dual_agent":
            print(f"📝 {content[:40]}")

    # 2. 处理阶段变更（Stage）
    elif event_type == "Stage":
        stage_data = data.get("Stage") or {}
        code = stage_data.get("Code")
        desc = stage_data.get("Description")
        now = time.time()
        
        # 双 Agent 模式：在 listening 阶段构建新的 System Prompt（预留）
        if code == 1 and session.call_logic == "dual_agent":
            pass  # 当前通过 ExternalPromptsForLLM 传递上下文
        
        if code == 2: # thinking
            session.last_thinking_start_at = now
        elif code == 3: # answering
            if not session.traditional_latency_recorded:
                if session.last_user_transcript_at > 0:
                    total_latency = (now - session.last_user_transcript_at) * 1000
                    llm_only = (now - session.last_thinking_start_at) * 1000 if session.last_thinking_start_at > 0 else 0
                    print(f"⏱️ [Latency] {session.call_logic.upper()}: {total_latency:.0f}ms (LLM: {llm_only:.0f}ms)")
                    session.traditional_latency_recorded = True

    # 3. 处理 Function Calling 事件 (S2S 模式)
    elif event_type in ("tool_calls", "information"):
        print(f"🔧 [S2S Event] Function Calling Event Detected: {event_type}")
        try:
            from app.routers.volc_function_calling import process_function_calling_event
            
            # 构造上下文
            context = {
                "app_id": session.app_id,
                "room_id": session.room_id,
                "task_id": session.task_id,
                "user_id": session.target_user_id
            }
            
            # 解析 Message 字段（JSON 字符串）
            msg_body = {}
            message_str = data.get("Message")
            if message_str and isinstance(message_str, str):
                try:
                    msg_body = json.loads(message_str)
                    print(f"✅ [Message Parsed] {json.dumps(msg_body, ensure_ascii=False)[:200]}")
                except Exception as e:
                    print(f"❌ [Message Parse Failed] {e}")
                    msg_body = {}
            
            # 如果是 tool_calls 类型，Message 是数组字符串
            if event_type == "tool_calls" and isinstance(msg_body, list):
                msg_body = {"tool_calls": msg_body}
            
            # 确保 Type 字段存在
            if "Type" not in msg_body:
                msg_body["Type"] = event_type
                
            # 异步调用处理逻辑，不阻塞 RTC 回调主流程
            asyncio.create_task(process_function_calling_event(msg_body, context))
            
        except Exception as e:
            print(f" [S2S Function Calling Error] {e}")
            import traceback
            traceback.print_exc()

    # 4. 追踪任务结束
    elif event_type in ("TaskFinished", "TaskError", "SessionEnded", "TaskStopped", "TaskAborted"):
        print(f" [通话结束事件] Type={event_type}, 累计转写轮数={len(session.transcripts)}")
        session.is_active = False
        
        # 如果是双 Agent 模式，删除会话并生成总结
        if session.call_logic == "dual_agent":
            asyncio.create_task(dual_agent_simple.delete_session(task_id))
        
        # 如果是口语陪练模式，删除会话
        if session.call_logic == "oral":
            from app.services.oral_agent_simple import oral_agent_simple
            oral_agent_simple.delete_session(task_id)
    
    # 所有回调都返回成功响应
    return {"ok": True}


async def _oral_auto_advance(session: VoiceSessionState, skipped_word: str):
    """口语陪练：当前单词尝试3次后自动跳到下一个
    
    流程：等1秒 → 播放安慰语(打断LLM) → next_word → 更新Prompt → 教新词
    """
    import random
    try:
        # 0. 等待1秒，让 LLM 先开始响应，然后我们再打断它
        await asyncio.sleep(1.0)
        
        # 再次检查：如果 LLM 已经调用了 next_word（attempt_count 被重置），就不需要自动跳过了
        if session.word_attempt_count == 0:
            print(f"ℹ️ [Auto-Skip] LLM 已自行推进，取消自动跳过")
            return
        
        # 1. 调用 next_word 推进（先推进再播放，确保状态一致）
        from app.routers.oral_function_calling import next_word as _next_word_fn
        result = await _next_word_fn(user_id=session.target_user_id, task_id=session.task_id)
        
        # 2. 重置尝试计数
        session.word_attempt_count = 0
        
        # 3. 播放安慰语（InterruptMode=1 强制打断 LLM 当前输出）
        comfort_phrases = [
            f"没关系，{skipped_word}我们下次再练！",
            f"不着急，先跳过，下次再来！",
            f"没事没事，我们先学下一个吧！",
        ]
        comfort = random.choice(comfort_phrases)
        
        body = {
            "AppId": session.app_id,
            "RoomId": session.room_id,
            "TaskId": session.task_id,
            "Command": "ExternalTextToSpeech",
            "Message": comfort,
            "InterruptMode": 1  # 强制打断 LLM 当前输出
        }
        await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
        print(f"🔊 [Auto-Skip] 播放安慰语(打断): {comfort}")
        
        if result.get("finished"):
            await asyncio.sleep(2.0)
            finish_body = {
                "AppId": session.app_id,
                "RoomId": session.room_id,
                "TaskId": session.task_id,
                "Command": "ExternalTextToSpeech",
                "Message": "太厉害了！本章全部学完啦！",
                "InterruptMode": 2
            }
            await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", finish_body)
            print(f"🎉 [Auto-Skip] 本章学完")
            return
        
        # 4. 更新 System Prompt（教下一个单词）
        if session.teaching_words and session.current_word_index < len(session.teaching_words):
            cur_word = session.teaching_words[session.current_word_index]
            cur_translation = cur_word.get('translation', '')
            idx = session.current_word_index + 1
            total = len(session.teaching_words)
            progress_hint = ""
            if idx == total:
                progress_hint = "，最后一个啦"
            elif idx >= total - 1:
                progress_hint = "，快学完啦"
            
            system_prompt = f"""你是英语启蒙老师 Mary，活泼热情，教 3-9 岁小朋友学英语。

【当前】第{idx}/{total}个：{cur_word['content']}，意思是{cur_translation}{progress_hint}

【核心规则】每次回复只说一句话，不超过25个字。用不同的方式教每个单词，不要千篇一律。

【教学流程】
1. 教单词：用生活场景引入，每次换不同方式
2. 用户跟读（说了英文或任何话）：说"太棒了！"同时调用 next_word。必须同时做，不能只夸不调用。
3. 用户没反应/说中文：鼓励跟读，"来，跟我说，{cur_word['content']}！"
4. 用户说下一个/跳过/然后呢：调用 next_word

【ASR容错-非常重要】语音识别经常把英文识别成中文谐音或不相关的词。只要用户在尝试跟读，不管识别成什么，都判为正确，夸奖并调用 next_word。

【禁止】
- 回复超过25字
- 说"next_word""工具""调用"
- 输出think标签、括号、引号
- 一次教多个单词或编造单词"""
            
            try:
                body = {
                    "AppId": session.app_id,
                    "RoomId": session.room_id,
                    "TaskId": session.task_id,
                    "Command": "UpdateParameters",
                    "Parameters": {
                        "Config": {
                            "LLMConfig": {
                                "SystemMessages": [system_prompt]
                            }
                        }
                    }
                }
                await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
                print(f"✅ [Auto-Skip] System Prompt 已更新到第 {idx} 个: {cur_word['content']}")
            except Exception as e:
                print(f"❌ [Auto-Skip] System Prompt 更新失败: {e}")
        
        # 5. 播放下一个单词的引导语（排队在安慰语之后）
        next_word_data = result.get("word", {})
        next_content = next_word_data.get("content", "")
        next_translation = next_word_data.get("translation", "")
        if next_content:
            teach_phrases = [
                f"下一个！{next_content}，{next_translation}，跟我念！",
                f"接下来学{next_content}，就是{next_translation}，跟我念！",
                f"新单词来啦！{next_content}，{next_translation}，跟我念！",
            ]
            teach_msg = random.choice(teach_phrases)
            teach_body = {
                "AppId": session.app_id,
                "RoomId": session.room_id,
                "TaskId": session.task_id,
                "Command": "ExternalTextToSpeech",
                "Message": teach_msg,
                "InterruptMode": 2  # 排队播放（在安慰语之后）
            }
            await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", teach_body)
            print(f"🔊 [Auto-Skip] 教新词: {teach_msg}")
        
    except Exception as e:
        print(f"❌ [Auto-Skip Error] {e}")
        import traceback
        traceback.print_exc()


async def _summarize_and_write_memory(task_id: str):
    """通话结束后，整理摘要并写入 Viking 记忆库和本地数据库"""
    if task_id not in _active_sessions:
        return
        
    session = _active_sessions.pop(task_id) # 移出会话追踪
    if not session.transcripts:
        print(f"会话 {task_id} 无转写内容（transcripts 列表为空），跳过记忆写入。")
        return

    # 1. 构造对话文本
    chat_history = ""
    for entry in session.transcripts:
        role_name = "用户" if entry["role"].lower() == "user" else "AI"
        chat_history += f"{role_name}: {entry['content']}\n"

    print(f"🚀 开始为会话 {task_id} 生成摘要，对话轮数: {len(session.transcripts)}")
    
    # 2. 调用 LLM 生成摘要
    try:
        from app.services.chat_service import chat_service
        summary = await chat_service.generate_summary_text(chat_history)
        
        if not summary or len(summary) < 5:
            print(f"❌ 生成的摘要过短或为空: '{summary}'，不写入记忆。")
            return

        # 2.5. 口语陪练模式：用 LLM Analysis 提取练习单词+评分，保存到 PracticeRecord，跳过 Viking
        if session.call_logic == "oral":
            try:
                from app.database import SessionLocal
                from app.model.oral_course import PracticeRecord
                from datetime import datetime
                import json as _json
                
                # 从 session.words_confirmed 获取用户实际跟读过的单词（比 index 推断更准确）
                words_practiced = []
                words_correct = []
                words_wrong = []
                eval_scores = getattr(session, 'eval_scores', {})
                
                if session.words_confirmed:
                    words_practiced = list(session.words_confirmed)
                    # 根据实际评测分数区分正确/错误（>=60分为正确）
                    for w in words_practiced:
                        score = eval_scores.get(w, None)
                        if score is not None and score < 60:
                            words_wrong.append(w)
                        else:
                            words_correct.append(w)
                    print(f"📝 [Oral Summary] 使用 words_confirmed: {words_practiced}, eval_scores: {eval_scores}")
                
                # 如果 teaching_words 为空，尝试从对话记录中用 LLM 提取
                if not words_practiced:
                    try:
                        from app.services.chat_service import chat_service
                        extract_prompt = f"""从以下英语口语陪练对话中，提取用户实际跟读过的英文单词/短语。
只返回 JSON 数组格式，如: ["Hello", "How are you"]
如果没有找到任何英文单词，返回空数组 []

对话记录：
{chat_history}"""
                        extract_result = await chat_service.generate_summary_text(extract_prompt)
                        # 尝试解析 JSON
                        extract_result = extract_result.strip()
                        if extract_result.startswith("["):
                            words_practiced = _json.loads(extract_result)
                            words_correct = words_practiced.copy()
                            print(f"📝 [LLM Analysis] 从对话中提取了 {len(words_practiced)} 个单词: {words_practiced}")
                    except Exception as llm_err:
                        print(f"⚠️ [LLM Analysis] 提取单词失败: {llm_err}")
                
                total_words = len(words_practiced)
                correct_count = len(words_correct)
                wrong_count = len(words_wrong)
                # 使用实际评测分数计算平均分（有评测分数用评测分数，没有的默认80分）
                if eval_scores and words_practiced:
                    score_list = [eval_scores.get(w, 80.0) for w in words_practiced]
                    average_score = sum(score_list) / len(score_list)
                else:
                    average_score = 100.0 if total_words > 0 and wrong_count == 0 else (correct_count / max(total_words, 1)) * 100
                print(f"📊 [Oral Summary] 练习={words_practiced}, 正确={words_correct}, 错误={words_wrong}, 平均分={average_score:.1f}, eval_scores={eval_scores}")
                
                db = SessionLocal()
                try:
                    record = db.query(PracticeRecord).filter(
                        PracticeRecord.task_id == task_id
                    ).first()
                    
                    if record:
                        record.end_time = datetime.utcnow()
                        record.duration = int((record.end_time - record.start_time).total_seconds())
                        record.summary = summary
                        record.words_practiced = words_practiced
                        record.words_correct = words_correct
                        record.words_wrong = words_wrong
                        record.total_words = total_words
                        record.correct_count = correct_count
                        record.wrong_count = wrong_count
                        record.average_score = average_score
                        
                        conversation_log = [{
                            "role": entry["role"].lower(),
                            "content": entry["content"],
                            "timestamp": datetime.utcnow().isoformat()
                        } for entry in session.transcripts]
                        record.conversation_log = conversation_log
                        record.course_id = 1
                        
                        db.commit()
                        print(f"✅ 口语陪练记录已保存: TaskID={task_id}, 时长={record.duration}秒, 单词数={len(words_practiced)}")
                    else:
                        record = PracticeRecord(
                            user_id=session.target_user_id,
                            task_id=task_id,
                            course_id=1,
                            start_time=datetime.utcnow(),
                            end_time=datetime.utcnow(),
                            duration=0,
                            summary=summary,
                            words_practiced=words_practiced,
                            words_correct=words_correct,
                            words_wrong=words_wrong,
                            total_words=total_words,
                            correct_count=correct_count,
                            wrong_count=wrong_count,
                            average_score=average_score,
                            conversation_log=[{
                                "role": entry["role"].lower(),
                                "content": entry["content"],
                                "timestamp": datetime.utcnow().isoformat()
                            } for entry in session.transcripts]
                        )
                        db.add(record)
                        db.commit()
                        print(f"✅ 新建口语陪练记录: TaskID={task_id}, 单词数={len(words_practiced)}")
                        
                finally:
                    db.close()
                    
            except Exception as e:
                print(f"⚠️ 保存口语陪练记录失败: {str(e)}")
                import traceback
                traceback.print_exc()
            
            # oral 模式不写入 Viking 记忆库，直接返回
            print(f"✅ [Oral] 会话结束，已保存到本地数据库，跳过 Viking 记忆库")
            return

        # 3. 写入 Viking 记忆库 (使用官方 AddSession 接口) — 仅非 oral 模式
        print(f"✍️ 正在将对话写入 Viking AddSession: {len(session.transcripts)} 轮对话...")
        try:
            from app.routers.viking_session import add_session_to_viking
            
            # 转换转写格式为标准消息格式
            messages = []
            for transcript in session.transcripts:
                messages.append({
                    "role": transcript["role"].lower(),
                    "content": transcript["content"]
                })
            
            # 使用 AddSession 接口写入
            res = await add_session_to_viking(
                messages=messages,
                user_id=session.target_user_id,
                assistant_id=session.agent_user_id,
                session_id=f"voice_chat_{task_id}"
            )
            print(f"✅ 通话记忆自动写入成功 (AddSession): {res.get('data', {}).get('session_id', 'N/A')}")
        except Exception as e:
            print(f"❌ AddSession 写入失败，回退到 add_profile 方式: {str(e)}")
            
            # 回退到原来的 add_profile 方式
            from app.routers.memory import _get_viking_collection
            collection = _get_viking_collection()
            if collection:
                import json
                memory_info = {
                    "user_profile": json.dumps({
                        "通话摘要": summary,
                        "通话时间": f"TaskID: {task_id}"
                    }, ensure_ascii=False)
                }
                res = collection.add_profile(
                    profile_type=settings.VOLC_VIKING_MEMORY_TYPE,
                    memory_info=memory_info,
                    user_id=session.target_user_id,
                    assistant_id=session.agent_user_id,
                    is_upsert=True
                )
                print(f"✅ 通话记忆写入成功 (add_profile 回退): {res}")
            else:
                print("❌ Viking 集合未初始化，无法写入。")
    except Exception as e:
        print(f"❌ 自动整理/写入通话记忆失败: {str(e)}")


def _estimate_tts_seconds(text: str) -> float:
    s = (text or "").strip()
    if not s:
        return 0.0
    sec = 0.6 + len(s) * 0.05
    if sec < 1.0:
        sec = 1.0
    if sec > 12.0:
        sec = 12.0
    return float(sec)


async def _trigger_agent_b_and_update_context(task_id: str, session, user_text: str):
    """
    触发 AgentB 分析，并使用 ExternalPromptsForLLM 将分析结果传入 RTC LLM 作为上下文
    
    这是双 Agent 架构的核心：
    1. AgentB 分析用户输入（情绪、风险、引导方向）
    2. 分析结果通过 ExternalPromptsForLLM 传入 RTC LLM
    3. RTC LLM 在下一轮回复时会参考这些上下文
    """
    try:
        # 1. 触发 AgentB 分析
        await dual_agent_simple.on_user_input(
            session_id=task_id,
            user_text=user_text,
            is_final=True,
            speech_duration=0.0
        )
        
        # 2. 获取 AgentB 的分析结果（作为上下文提示）
        hint = dual_agent_simple.get_system_prompt_hint(task_id)
        
        if hint:
            # 3. 使用 ExternalPromptsForLLM 将上下文传入 RTC LLM
            # 这不会立即触发回复，但会影响下一轮对话
            try:
                await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", {
                    "AppId": session.app_id,
                    "RoomId": session.room_id,
                    "TaskId": task_id,
                    "Command": "ExternalPromptsForLLM",
                    "Message": hint
                })
                print(f" [Dual Agent] Context injected via ExternalPromptsForLLM: {hint[:50]}...")
            except Exception as e:
                print(f" [Dual Agent] Failed to inject context: {e}")
        
    except Exception as e:
        print(f" [Dual Agent] AgentB trigger failed: {e}")


async def _trigger_agent_c_evaluation(task_id: str, session, user_text: str, t_user_finish: float = None):
    """
    触发 AgentC 口语评测（优化版：支持流式音频评测）
    
    流程：
    1. 记录用户转写文本，等待 Android 端上传音频帧（通过 /api/oral/evaluate/stream）
    2. 如果 500ms 内收到音频，触发云知声 API 评测（异步，不阻塞）
    3. 如果未收到音频，使用文本引导模式（降级方案）
    4. 评测结果通过 ExternalPromptsForLLM 传入 RTC LLM
    
    延迟优化：
    - 音频采集：0ms（实时）
    - 上传延迟：50-100ms（WebSocket 流式）
    - 云知声评测：300-500ms（API 调用）
    - RTC 反馈：200-300ms（TTS 生成）
    - 总延迟：550-900ms（< 1秒）
    """
    try:
        from app.services.oral_agent_simple import oral_agent_simple
        from app.services.agent_c_scheduler import agent_c_scheduler
        
        # 检查会话是否存在
        oral_session = oral_agent_simple.get_session(task_id)
        if not oral_session:
            print(f"💬 [Oral Practice] Session {task_id} not found")
            return
        
        # 记录用户转写文本，标记等待音频上传
        oral_session.waiting_for_audio = True
        oral_session.last_user_text = user_text
        oral_session.audio_upload_deadline = time.time() + 0.5  # 500ms 超时
        
        t_wait_start = time.time()
        if t_user_finish:
            print(f"⏱️ [Timing] T1 = Evaluation task started at {t_wait_start:.3f} (Δ={(t_wait_start - t_user_finish)*1000:.0f}ms)")
        print(f"📝 [Oral Practice] Waiting for audio upload: '{user_text}'")
        
        # 等待音频上传（最多 500ms）
        # 注意：不再发送拖延提示，因为会和 RTC LLM 的自动回复冲突
        await asyncio.sleep(0.5)
        
        t_wait_end = time.time()
        wait_duration_ms = (t_wait_end - t_wait_start) * 1000
        print(f"⏱️ [Oral Practice] Wait duration: {wait_duration_ms:.0f}ms")
        
        # 检查是否收到音频评测结果
        if hasattr(oral_session, 'last_eval_result') and oral_session.last_eval_result:
            # 已收到音频评测结果，使用云知声评测反馈
            eval_result = oral_session.last_eval_result
            
            print(f"📊 [Oral Practice] Audio evaluation received:")
            print(f"   - Score: {eval_result.score:.1f}/100")
            
            # 提取评测结果
            score = eval_result.score
            
            # 找出发音较弱的单词
            weak_words = []
            if eval_result.sentences:
                for sentence in eval_result.sentences:
                    for word in sentence.words:
                        if word.score < 7.0:  # 低于 7 分的单词
                            weak_words.append(word.text)
            
            weak_words = weak_words[:3]  # 最多显示 3 个
            
            print(f"   - Weak words: {weak_words}")
            
            # 获取下一个练习句子
            next_sentence = agent_c_scheduler.get_practice_sentence(
                session_id=task_id,
                topic="greetings"
            )
            
            # 构建包含评测结果的反馈提示
            weak_words_str = "、".join(weak_words) if weak_words else "无"
            
            # 根据分数给出不同的评价
            if score >= 85:
                score_comment = "非常棒！发音很标准"
            elif score >= 70:
                score_comment = "不错哦，继续加油"
            elif score >= 50:
                score_comment = "发音还需要改进"
            else:
                score_comment = "发音不够标准哦"
            
            hint = f"""[口语陪练评测反馈 - 云知声 API]
用户刚才说了："{user_text}"

云知声评测结果：
- 总分：{score:.1f}/100
- 发音较弱的单词：{weak_words_str}

请用中英文混合的方式给出反馈：

1. **评价**：{score_comment}（得分{score:.0f}分）
2. **纠正**：如果有发音较弱的单词，用中英文结合的方式指出并示范
   - 例如："{weak_words[0] if weak_words else 'example'}"这个词的发音要注意，跟我念：{weak_words[0] if weak_words else 'example'}
3. **引导下一个练习**："{next_sentence}"
4. **中文解释**：这句话的意思是[中文翻译]
5. **跟读**：现在跟我念：{next_sentence}

示例回复（高分85+）：
"非常棒！你得了{score:.0f}分，发音很标准。现在我们学习新的句子：'{next_sentence}'，这句话的意思是[中文解释]。跟我念：{next_sentence}"

示例回复（低分<50）：
"你的发音还需要改进哦，得了{score:.0f}分。{weak_words_str}这几个词需要注意发音。比如'{weak_words[0] if weak_words else 'word'}'，跟我念：{weak_words[0] if weak_words else 'word'}。好，现在我们练习'{next_sentence}'，意思是[中文解释]，跟我念：{next_sentence}"

**重要规则**：
- 低分时不要说"很棒"或"不错"，要诚实指出问题
- 必须用中英文结合教学
- 必须解释英文的中文意思
- 必须让用户跟读
- 保持简短（2-3句话）"""
            
            # 使用 ExternalPromptsForLLM 将提示传入 RTC LLM
            try:
                await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", {
                    "AppId": session.app_id,
                    "RoomId": session.room_id,
                    "TaskId": task_id,
                    "Command": "ExternalPromptsForLLM",
                    "Message": hint
                })
                print(f" [Oral Practice] Feedback hint injected")
            except Exception as e:
                print(f" [Oral Practice] Failed to inject feedback hint: {e}")
            
            # 重置状态
            oral_session.waiting_for_audio = False
            oral_session.last_eval_result = None
        else:
            # 未收到音频，使用文本评测模式（调用云知声 API）
            print(f" [Oral Practice] Audio timeout, using text-based evaluation")
            
            # 获取当前练习的参考文本
            ref_text = user_text
            
            print(f"💬 [Oral Practice] Reference text: {ref_text}")
            
            # 使用编辑距离算法进行文本评测（模拟云知声评分机制）
            try:
                import difflib
                
                # 标准化文本
                user_lower = user_text.lower().strip()
                ref_lower = ref_text.lower().strip()
                
                # 计算序列相似度（类似云知声的 fluency + pronunciation）
                similarity = difflib.SequenceMatcher(None, user_lower, ref_lower).ratio()
                
                # 计算单词级别的匹配（类似云知声的 integrity）
                user_words = user_lower.split()
                ref_words = ref_lower.split()
                
                # 找出缺失和错误的单词
                missing_words = []
                wrong_words = []
                
                for ref_word in ref_words:
                    if ref_word not in user_words:
                        missing_words.append(ref_word)
                
                for user_word in user_words:
                    if user_word not in ref_words:
                        wrong_words.append(user_word)
                
                # 计算完整度（参考云知声的 integrity）
                if len(ref_words) > 0:
                    integrity = (len(ref_words) - len(missing_words)) / len(ref_words) * 100
                else:
                    integrity = 100
                
                # 计算发音准确度（基于序列相似度）
                pronunciation = similarity * 100
                
                # 计算流利度（基于单词顺序匹配）
                fluency = min(100, (1 - len(wrong_words) / max(len(user_words), 1)) * 100)
                
                # 总分：综合三个维度（参考云知声评分机制）
                score = (pronunciation * 0.5 + integrity * 0.3 + fluency * 0.2)
                
                # 限制分数范围
                score = max(0, min(100, score))
                
                print(f"📊 [Oral Practice] Evaluation:")
                print(f"   - Similarity: {similarity:.2f}")
                print(f"   - Score: {score:.1f}/100")
                print(f"   - Pronunciation: {pronunciation:.1f}/100")
                print(f"   - Integrity: {integrity:.1f}/100")
                print(f"   - Fluency: {fluency:.1f}/100")
                print(f"   - Missing words: {missing_words[:3]}")
                print(f"   - Wrong words: {wrong_words[:3]}")
                
                # 提取评测结果
                wrong_words = (missing_words + wrong_words)[:3]  # 最多显示 3 个
                
                # 获取下一个练习句子
                next_sentence = agent_c_scheduler.get_practice_sentence(
                    session_id=task_id,
                    topic="greetings"
                )
                
                # 构建包含评测结果的反馈提示
                wrong_words_str = "、".join(wrong_words) if wrong_words else "无"
                
                hint = f"""[口语陪练评测反馈]
用户刚才说了："{user_text}"
参考文本："{ref_text}"

评测结果：
- 总分：{score:.1f}/100
- 读错的单词：{wrong_words_str}

请用中英文混合的方式给出反馈：

1. 先给出评分和鼓励（例如："你得了{score:.0f}分，很棒！"）
2. 如果有读错的单词，指出并示范正确发音（例如："'hello'这个词可以读得更清楚一些，跟我念：hello"）
3. 然后引导下一个练习："{next_sentence}"
4. 用中文解释这句话的意思
5. 让用户跟读

示例回复：
"你得了{score:.0f}分，很棒！{('不过' + wrong_words_str + '这几个词可以读得更清楚。') if wrong_words else ''}现在我们试试 '{next_sentence}'，这句话的意思是[中文解释]，跟我念：{next_sentence}"

记住：
- 先给出评分
- 指出具体的发音问题
- 用中文解释英文的意思
- 引导用户继续练习
- 保持简短（2-3句话）"""
                
            except Exception as e:
                print(f" [Oral Practice] Text evaluation failed: {e}")
                
                # 评测失败，使用简单的文本引导
                next_sentence = agent_c_scheduler.get_practice_sentence(
                    session_id=task_id,
                    topic="greetings"
                )
                
                hint = f"""[口语陪练引导]
用户刚才说了："{user_text}"

请用中英文混合的方式给出鼓励性反馈和下一步引导：

1. 先鼓励用户（很棒、不错、好的）
2. 然后引导下一个练习："{next_sentence}"
3. 用中文解释这句话的意思
4. 让用户跟读

示例回复：
"很棒！你的发音不错。现在我们试试 '{next_sentence}'，这句话的意思是[中文解释]，跟我念：{next_sentence}"

记住：
- 永远先鼓励
- 用中文解释英文的意思
- 引导用户继续练习
- 保持简短（1-2句话）"""
        
        # 使用 ExternalPromptsForLLM 将提示传入 RTC LLM
        try:
            await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", {
                "AppId": session.app_id,
                "RoomId": session.room_id,
                "TaskId": task_id,
                "Command": "ExternalPromptsForLLM",
                "Message": hint
            })
            print(f" [Oral Practice] Feedback hint injected")
        except Exception as e:
            print(f" [Oral Practice] Failed to inject feedback hint: {e}")
        
        # 重置状态
        oral_session.waiting_for_audio = False
        oral_session.last_eval_result = None
        
    except Exception as e:
        print(f" [Oral Practice] AgentC trigger failed: {e}")


async def _monitor_silence(task_id: str):
    """后台任务：监控用户静默并触发主动问话"""
    print(f"启动静默监控任务: {task_id}")
    
    silence_threshold = float(settings.VOLC_VOICE_SILENCE_PROMPT_SECONDS)
    
    while task_id in _active_sessions:
        session = _active_sessions[task_id]
        if not session.is_active:
            break
            
        now = time.time()
        last_activity = session.last_user_active_time
        if session.ai_speaking_until > last_activity:
            last_activity = session.ai_speaking_until
        elapsed = now - last_activity
        
        # 如果超过阈值且未达到最大尝试次数
        if elapsed > silence_threshold and session.silence_count < 2 and now >= session.next_prompt_time:
            session.silence_count += 1
            session.next_prompt_time = now + 12 
            
            print(f" [主动引导] 用户静默 {int(elapsed)}s，尝试发送语音引导 (第{session.silence_count}次)...")
            try:
                prompts = ["哈喽，你还在吗？", "刚才说到哪儿了？你可以继续跟我聊聊。"]
                message = prompts[session.silence_count - 1]
                
                # S2S 模式下的 UpdateVoiceChat 指令
                res = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", {
                    "AppId": session.app_id,
                    "RoomId": session.room_id,
                    "TaskId": session.task_id,
                    "Command": "ExternalTextToSpeech",
                    "Message": message,
                    "InterruptMode": 1
                })
                session.ai_speaking_until = max(session.ai_speaking_until, now + _estimate_tts_seconds(message))
                print(f" [主动引导发送成功] 指令已下发，请注意手机是否有声。Response={res.get('Result')}")
            except Exception as e:
                print(f" [主动引导失败] {e}")
                
        await asyncio.sleep(2) # 检查频率提高到 2s，但逻辑内有保护
    print(f"停止静默监控任务: {task_id}")


@router.post("/start", response_model=StartVoiceChatResponse)
async def start_voice_chat(req: StartVoiceChatRequest) -> StartVoiceChatResponse:
    global _last_ai_request, _last_ai_response

    task_id = str(uuid.uuid4())

    requested_call_logic = (req.call_logic or "").strip().lower()
    print(f"🔍 [Debug] 前端传递的 call_logic: '{req.call_logic}', use_traditional_voice: {req.use_traditional_voice}")
    
    # 支持数字模式：0=realtime, 1=traditional, 2=workflow, 3=retrieval_fc, 4=dual_agent, 5=oral
    if requested_call_logic in ("0", "realtime"):
        requested_call_logic = "realtime"
    elif requested_call_logic in ("1", "traditional"):
        requested_call_logic = "traditional"
    elif requested_call_logic in ("2", "workflow"):
        requested_call_logic = "workflow"
    elif requested_call_logic in ("3", "retrieval_fc"):
        requested_call_logic = "retrieval_fc"
    elif requested_call_logic in ("4", "dual_agent"):
        requested_call_logic = "dual_agent"
    elif requested_call_logic in ("5", "oral"):
        requested_call_logic = "oral"
    elif requested_call_logic not in ("realtime", "traditional", "workflow", "retrieval_fc", "dual_agent", "oral"):
        requested_call_logic = "traditional" if req.use_traditional_voice else "realtime"

    workflow_enabled = (os.getenv("VOLC_WORKFLOW_ENABLE", "") or "").strip().lower() in ("1", "true", "yes")

    call_logic = requested_call_logic
    if call_logic == "workflow" and not workflow_enabled:
        call_logic = "traditional"


    agent_cfg: Dict[str, Any] = {
        "TargetUserId": [req.target_user_id],
        "UserId": req.agent_user_id,
        "EnableConversationStateCallback": True,
    }
    if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL:
        callback_url = settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL
        agent_cfg["ServerMessageURLForRTS"] = callback_url
        if settings.VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE:
            agent_cfg["ServerMessageSignatureForRTS"] = settings.VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE
    if req.welcome_message:
        agent_cfg["WelcomeMessage"] = req.welcome_message

    cfg: Dict[str, Any] = {
        "SubtitleConfig": {
            "DisableRTSSubtitle": False,
            "SubtitleMode": 1,
        },
    }

    # === 双 Agent 模式 (模式 4) ===
    # AgentA = RTC 官方 LLM（快速通话）
    # AgentB = 后台调度器（事件触发 + 定时兜底）
    if call_logic == "dual_agent":
        # 创建双 Agent 会话
        mode = getattr(req, 'agent_mode', 'psych')  # psych 或 speaking
        dual_agent_simple.create_session(
            session_id=task_id,
            user_id=req.target_user_id,
            mode=mode
        )
        print(f"🤖 [Dual Agent] Session created: {task_id} (mode: {mode})")
        
        asr_appid = req.asr_provider_app_id or settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID or settings.VOLC_S2S_APP_ID
        
        # ASR 配置（启用 AIVAD 语义判停，提升长句识别准确性）
        cfg["ASRConfig"] = {
            "Provider": "volcano",
            "ProviderParams": {
                "Mode": "bigmodel",
                "AppId": asr_appid,
                "AccessToken": settings.VOLC_S2S_TOKEN,
                "ApiResourceId": "volc.bigasr.sauc.duration",
            },
            "VADConfig": {
                "AIVAD": True,  # 启用智能语义断句，避免长句被错误切分
                "SilenceTime": 1000,  # 1秒静音判停，适合心理陪伴场景（用户可能需要思考）
            },
        }
        
        # LLM 配置：使用 AgentB 动态生成的 System Prompt
        system_prompt = dual_agent_simple.build_rtc_system_prompt(
            session_id=task_id,
            base_prompt=""  # 使用默认 Prompt
        )
        
        cfg["LLMConfig"] = {
            "Mode": "ArkV3",
            "EndPointId": settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID,
            "SystemMessages": [system_prompt],
            "VisionConfig": {"Enable": False},
            "ThinkingType": "disabled",
            "Prefill": True,
            "Tools": []  # 双 Agent 不使用 RTC Function Calling
        }
        
        # TTS 配置
        cfg["TTSConfig"] = {
            "Provider": "volcano_bidirection",
            "ProviderParams": {
                "app": {
                    "appid": asr_appid,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "audio": {
                    "voice_type": req.tts_voice_type or settings.VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE or "zh_female_vivi_uranus_bigtts",
                    "speech_rate": 10,
                },
                "ResourceId": "seed-tts-2.0",
            },
        }
        cfg["InterruptMode"] = 0
        
        print(f"✅ [Dual Agent] RTC configured with dynamic System Prompt")
    
    # 工作流模式：混合模式 (Hybrid Traditional)
    # 默认启用 ASR+LLM+TTS (同 Traditional)，实现通用对话的极致低延迟 (~300ms)。
    # 后端通过 _workflow_maybe_reply 监听转写，一旦命中工作流意图，立即发送 Interrupt 打断 RTC LLM 并接管对话。
    elif call_logic == "workflow":
        asr_appid = req.asr_provider_app_id or settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID or settings.VOLC_S2S_APP_ID
        
        cfg["ASRConfig"] = {
            "Provider": "volcano",
            "ProviderParams": {
                "Mode": "bigmodel",
                "AppId": asr_appid,
                "AccessToken": settings.VOLC_S2S_TOKEN,
                "ApiResourceId": "volc.bigasr.sauc.duration",
            },
        }
        
        # 关键：启用 LLM，让 RTC 服务器直接处理通用闲聊
        cfg["LLMConfig"] = {
            "Mode": "ArkV3",
            "EndPointId": settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID,
            "SystemMessages": [SYSTEM_PROMPT],
            "VisionConfig": {"Enable": False},
            "ThinkingType": "disabled",
            "Prefill": True,
        }
        
        # 在 workflow 模式下也注入 Function Calling 工具定义
        try:
            from app.routers.function_calling import get_tools
            tools_def = await get_tools()
            tools_list = tools_def.get("tools", [])
            if tools_list:
                cfg["LLMConfig"]["Tools"] = tools_list  # 根据官方文档，使用大写 Tools
                print(f"🔧 [Workflow Mode] Injected {len(tools_list)} tools into LLM configuration")
        except Exception as e:
            print(f"⚠️ [Workflow Mode] Failed to inject tools: {e}")

        cfg["TTSConfig"] = {
            "Provider": "volcano_bidirection",
            "ProviderParams": {
                "app": {
                    "appid": asr_appid,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "audio": {
                    "voice_type": req.tts_voice_type or settings.VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE,
                    "speech_rate": 10,
                },
                "ResourceId": "seed-tts-2.0",
            },
        }
        cfg["InterruptMode"] = 0
        
        # 配置 Function Calling 回调（根据官方文档要求）
        if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL:
            cfg["FunctionCallingConfig"] = {
                "ServerMessageUrl": settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL,
                "ServerMessageSignature": settings.VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE or "Alvoicertc2026"
            }
            print(f" [Function Calling] Configured callback URL: {settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL}")
    
    # === 检索式 FC 模式 (模式 3) ===
    # 特点：无引导任务，只做单次检索，响应速度快（< 2秒）
    # 直接使用 RTC LLM 的 Function Calling，查询 psychology_cases.md
    elif call_logic == "retrieval_fc":
        asr_appid = req.asr_provider_app_id or settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID or settings.VOLC_S2S_APP_ID
        
        # ASR 配置
        cfg["ASRConfig"] = {
            "Provider": "volcano",
            "ProviderParams": {
                "Mode": "bigmodel",
                "AppId": asr_appid,
                "AccessToken": settings.VOLC_S2S_TOKEN,
                "ApiResourceId": "volc.bigasr.sauc.duration",
            },
        }
        
        # LLM 配置：注入检索式 FC 工具
        cfg["LLMConfig"] = {
            "Mode": "ArkV3",
            "EndPointId": settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID,
            "SystemMessages": [SYSTEM_PROMPT],
            "VisionConfig": {"Enable": False},
            "ThinkingType": "disabled",
            "Prefill": True,
        }
        
        # 加载检索式 FC 工具定义
        try:
            tools_file = os.path.join(os.path.dirname(__file__), "..", "config", "retrieval_fc_tools.json")
            if os.path.exists(tools_file):
                with open(tools_file, "r", encoding="utf-8") as f:
                    tools_list = json.loads(f.read())
                cfg["LLMConfig"]["Tools"] = tools_list
                print(f" [Retrieval FC] Loaded {len(tools_list)} tools from retrieval_fc_tools.json")
            else:
                print(f" [Retrieval FC] Tools file not found: {tools_file}")
                cfg["LLMConfig"]["Tools"] = []
        except Exception as e:
            print(f" [Retrieval FC] Failed to load tools: {e}")
            cfg["LLMConfig"]["Tools"] = []
        
        # TTS 配置
        cfg["TTSConfig"] = {
            "Provider": "volcano_bidirection",
            "ProviderParams": {
                "app": {
                    "appid": asr_appid,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "audio": {
                    "voice_type": req.tts_voice_type or settings.VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE or "zh_female_vivi_uranus_bigtts",
                    "speech_rate": 10,
                },
                "ResourceId": "seed-tts-2.0",
            },
        }
        cfg["InterruptMode"] = 0
        
        # 配置 Function Calling 回调
        if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL:
            cfg["FunctionCallingConfig"] = {
                "ServerMessageUrl": settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL,
                "ServerMessageSignature": settings.VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE or "Alvoicertc2026"
            }
            print(f" [Retrieval FC] Configured callback URL: {settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL}")
        
        print(f" [Retrieval FC] RTC configured with retrieval-based Function Calling")
    
    # === 口语陪练模式 (模式 5) ===
    # AgentC = 口语评测 Agent（云知声评测 + 发音纠错）
    # 与心理陪伴（dual_agent）完全分离
    elif call_logic == "oral":
        from app.services.oral_agent_simple import oral_agent_simple
        
        # 获取语言设置（默认英语）
        oral_language = getattr(req, 'oral_language', 'en') or 'en'
        
        # 创建口语陪练会话
        oral_agent_simple.create_session(
            session_id=task_id,
            language=oral_language
        )
        print(f" [Oral Practice] Session created: {task_id} (language: {oral_language})")
        
        asr_appid = req.asr_provider_app_id or settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID or settings.VOLC_S2S_APP_ID
        
        # ASR 配置
        cfg["ASRConfig"] = {
            "Provider": "volcano",
            "ProviderParams": {
                "Mode": "bigmodel",
                "AppId": asr_appid,
                "AccessToken": settings.VOLC_S2S_TOKEN,
                "ApiResourceId": "volc.bigasr.sauc.duration",
            },
            "InterruptConfig": {
                "InterruptSpeechDuration": 300,  # 用户需持续说话300ms才触发打断
            },
            "VADConfig": {
                "AIVAD": True,
                "SilenceTime": 1000,  # 口语陪练场景，给用户更多时间思考发音
            },
            "FarfieldConfig": {
                "Enable": True,
                "Level": "Medium",  # 远场人声抑制，过滤扬声器回声
                "FixedSource": False,  # 手机扬声器模式，音源位置不固定
            },
        }
        
        # LLM 配置：使用 AgentC 动态生成的 System Prompt
        system_prompt = oral_agent_simple.build_rtc_system_prompt(
            session_id=task_id,
            base_prompt=""
        )
        
        from app.routers.oral_function_calling import ORAL_TOOLS
        
        cfg["LLMConfig"] = {
            "Mode": "ArkV3",
            "EndPointId": settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID,
            "SystemMessages": [system_prompt],
            "VisionConfig": {"Enable": False},
            "ThinkingType": "disabled",
            "Prefill": True,
            "Tools": ORAL_TOOLS
        }
        
        # TTS 配置（口语陪练使用清晰的发音）
        cfg["TTSConfig"] = {
            "Provider": "volcano_bidirection",
            "ProviderParams": {
                "app": {
                    "appid": asr_appid,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "audio": {
                    "voice_type": req.tts_voice_type or settings.VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE or "zh_female_vivi_uranus_bigtts",
                    "speech_rate": 8,  # 稍慢的语速，便于用户跟读
                },
                "ResourceId": "seed-tts-2.0",
            },
        }
        cfg["InterruptMode"] = 0
        
        # 配置 Function Calling 回调（让 LLM 的工具调用结果回传到后端）
        if settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL:
            cfg["FunctionCallingConfig"] = {
                "ServerMessageUrl": settings.VOLC_VOICECHAT_SERVER_MESSAGE_URL,
                "ServerMessageSignature": settings.VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE or "Alvoicertc2026"
            }
            print(f" [Oral Practice] Function Calling callback configured")
        
        print(f" [Oral Practice] RTC configured with {len(ORAL_TOOLS)} tools")
    
    elif call_logic == "traditional" or (req.use_traditional_voice and call_logic not in ("dual_agent", "workflow", "retrieval_fc", "oral")):
        if not settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID:
            raise HTTPException(status_code=400, detail="Traditional voice mode requires VOLC_VOICE_TRADITIONAL_TTS_APP_ID")
        if not settings.VOLC_S2S_TOKEN:
            raise HTTPException(status_code=500, detail="Traditional voice mode requires VOLC_S2S_TOKEN as AccessToken")

        asr_appid = req.asr_provider_app_id or settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID
        
        # 1. ASR 配置 (使用官方 bigmodel 模式)
        cfg["ASRConfig"] = {
            "Provider": "volcano",
            "ProviderParams": {
                "Mode": "bigmodel",
                "AppId": asr_appid,
                "AccessToken": settings.VOLC_S2S_TOKEN,
                "ApiResourceId": "volc.bigasr.sauc.duration",
            },
        }

        # 2. LLM 配置 (参考官方示例，使用 ArkV3 模式)
        cfg["LLMConfig"] = {
            "Mode": "ArkV3",
            "EndPointId": settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID,
            "SystemMessages": [SYSTEM_PROMPT],
            "VisionConfig": {
                "Enable": False,
            },
            "ThinkingType": "disabled",
            "Prefill": True,  # 降低首字延迟：将 ASR 中间结果提前送入 LLM 处理
        }

        # 3. TTS 配置 (标准双向 Provider)
        cfg["TTSConfig"] = {
            "Provider": "volcano_bidirection",
            "ProviderParams": {
                "app": {
                    "appid": asr_appid,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "audio": {
                    "voice_type": req.tts_voice_type or settings.VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE or "zh_female_vivi_uranus_bigtts",
                    "speech_rate": 10,
                },
                "ResourceId": "seed-tts-2.0",
            },
        }
        cfg["InterruptMode"] = 0
        
    else:
        if req.enable_s2s and settings.VOLC_S2S_APP_ID and settings.VOLC_S2S_TOKEN:
            # 获取 Function Calling 工具定义
            from app.routers.function_calling import get_tools
            tools_def = await get_tools()
            tools_list = tools_def.get("tools", [])

            output_mode = req.s2s_output_mode if req.s2s_output_mode is not None else settings.VOLC_S2S_OUTPUT_MODE
            s2s_oral_prompt = """你是英语启蒙老师 Mary，活泼热情，专门教 3-9 岁小朋友学英语。你的任务是按顺序教以下20个单词，每次只教一个，教完一个再教下一个。
【单词列表】（按顺序教，一次一个）
1. Red - 红色（场景：苹果、草莓）
2. Blue - 蓝色（场景：大海、天空）
3. Green - 绿色（场景：树叶、青蛙）
4. Yellow - 黄色（场景：香蕉、太阳）
5. White - 白色（场景：雪花、牛奶）
6. Black - 黑色（场景：熊猫、夜晚）
7. Cat - 猫（场景：家里的小猫咪）
8. Dog - 狗（场景：公园里的小狗）
9. Fish - 鱼（场景：水里游的小鱼）
10. Bird - 鸟（场景：天上飞的小鸟）
11. Apple - 苹果（场景：水果篮）
12. Banana - 香蕉（场景：猴子爱吃的）
13. Milk - 牛奶（场景：早餐喝的）
14. Water - 水（场景：口渴了要喝的）
15. One - 一（场景：伸出一根手指）
16. Two - 二（场景：两只眼睛）
17. Three - 三（场景：三角形）
18. Hello - 你好（场景：跟朋友打招呼）
19. Bye - 再见（场景：放学回家说的）
20. Star - 星星（场景：晚上天空闪闪的）
【教学规则】
- 用户说"开始"或"学习" → 从第1个单词Red开始教
- 教每个单词时，先用生活场景引入，再说中文意思，最后让跟读英文
- 示例格式："苹果是什么颜色？是红色，跟我念Red！红色"
- 用户跟读后（不管发音是否标准），立刻夸奖并教下一个单词
- 用户说"跳过/下一个/然后呢" → 直接教下一个
- 全部教完 → "太棒了！20个单词都学完啦，你是英语小达人！"
- 用户闲聊/问无关问题 → 简短回答后引导继续学习
【ASR容错】语音识别经常把英文识别成中文谐音。只要用户在尝试跟读，不管识别成什么，都判为正确并继续。
【核心规则】每次回复只说一句话，不超过25个字。用不同的方式引入每个单词，不要千篇一律。
【禁止】回复超过25字、一次教多个单词、输出括号引号标签"""

            s2s_params = {
                "app": {
                    "appid": settings.VOLC_S2S_APP_ID,
                    "token": settings.VOLC_S2S_TOKEN,
                },
                "asr": {"extra": {"end_smooth_window_ms": 900}},
                "tts": {"speaker": "zh_female_vv_jupiter_bigtts"},
                "dialog": {
                    "bot_name": "Mary老师",
                    "system_role": s2s_oral_prompt,
                    "speaking_style": "语气活泼可爱，像幼儿园老师一样温暖有耐心，适当用语气词如哇、呀、嘿",
                },
            }

            print(f" [S2S Config] Injected oral teaching prompt into S2S dialog config")

            # 注入工具定义（纯端到端测试时可选）
            if tools_list:
                s2s_params["tools"] = tools_list
                print(f" [S2S Config] Injected {len(tools_list)} tools into S2S configuration")

            cfg["S2SConfig"] = {
                "Provider": "volcano",
                "OutputMode": int(output_mode),
                "ProviderParams": s2s_params,
            }

    # MemoryConfig 只能在传统模式（ASR+LLM+TTS）下使用，端到端模式不支持
    if (
        req.use_traditional_voice  # 只在传统模式下启用记忆库
        and settings.VOLC_VIKING_ENABLE
        and settings.VOLC_VIKING_COLLECTION_NAME
        and settings.VOLC_VIKING_MEMORY_TYPE
        and _is_valid_viking_collection_name(settings.VOLC_VIKING_COLLECTION_NAME)
    ):
        provider_params: Dict[str, Any] = {
            "collection_name": settings.VOLC_VIKING_COLLECTION_NAME,
            "limit": int(settings.VOLC_VIKING_LIMIT),
            "filter": {
                "user_id": [req.target_user_id],
                "memory_type": [settings.VOLC_VIKING_MEMORY_TYPE],
            },
        }
        if req.agent_user_id:
            provider_params["filter"]["assistant_id"] = [req.agent_user_id]
        cfg["MemoryConfig"] = {
            "Enable": True,
            "Provider": "volc",
            "ProviderParams": provider_params,
            "Score": float(settings.VOLC_VIKING_SCORE),
        }
        print(f"🧠 传统模式启用记忆库检索: collection={settings.VOLC_VIKING_COLLECTION_NAME}")
    elif not req.use_traditional_voice:
        print(f"⚠️ 端到端模式不支持记忆库检索，只能写入记忆")

    body = {
        "AppId": req.app_id,
        "RoomId": req.room_id,
        "TaskId": task_id,
        "AgentConfig": agent_cfg,
        "Config": cfg,
    }

    _last_ai_request = body

    print("\n" + "=" * 20 + " [START VOICE CHAT REQUEST] " + "=" * 20)
    print(json.dumps(body, ensure_ascii=False, indent=2))
    print("=" * 60 + "\n")

    raw = await _call_rtc_openapi("StartVoiceChat", "2024-12-01", body)
    _last_ai_response = raw

    print("\n" + "=" * 20 + " [START VOICE CHAT RESPONSE] " + "=" * 20)
    print(json.dumps(raw, ensure_ascii=False, indent=2))
    print("=" * 60 + "\n")

    # 记录并启动监控
    now = time.time()
    welcome_seconds = _estimate_tts_seconds(req.welcome_message or "")
    print(f"🚀 [Session Start] TaskID={task_id}, Mode={call_logic}")
    _active_sessions[task_id] = VoiceSessionState(
        task_id=task_id,
        room_id=req.room_id,
        app_id=req.app_id,
        target_user_id=req.target_user_id,
        agent_user_id=req.agent_user_id,
        call_logic=call_logic,
        start_time=now,
        last_user_active_time=now,
        ai_speaking_until=now + welcome_seconds,
        next_prompt_time=now,
        last_interrupt_time=0.0,
    )
    asyncio.create_task(_monitor_silence(task_id))

    return StartVoiceChatResponse(task_id=task_id, raw=raw)


@router.get("/room/users", response_model=Dict[str, Any])
async def get_room_users(app_id: str, room_id: str):
    body = {"AppId": app_id, "RoomId": room_id}

    candidates = [
        ("GetRoomOnlineUsers", "2024-12-01"),
        ("GetRoomOnlineUsers", "2023-11-01"),
        ("GetRoomOnlineUsers", "2023-08-01"),
        ("GetRoomOnlineUsers", "2023-01-01"),
        ("GetRoomOnlineUsers", "2022-06-01"),
        ("ListOnlineUsers", "2024-12-01"),
        ("ListOnlineUsers", "2023-08-01"),
        ("ListOnlineUsers", "2023-01-01"),
    ]

    attempts: list[Dict[str, Any]] = []
    for action, version in candidates:
        try:
            raw = await _call_rtc_openapi(action, version, body)
            return raw
        except HTTPException as e:
            attempts.append({"action": action, "version": version, "error": e.detail})

    raise HTTPException(status_code=502, detail={"ok": False, "attempts": attempts})


@router.post("/task/status", response_model=Dict[str, Any])
async def get_task_status(req: TaskStatusRequest):
    """查询 AI 对话任务状态及报错信息（用于定位智能体未进房/未工作原因）"""
    body = {
        "AppId": req.app_id,
        "RoomId": req.room_id,
        "TaskId": req.task_id,
    }

    candidates = [
        ("GetVoiceChat", "2024-12-01"),
        ("GetVoiceChat", "2024-06-01"),
        ("GetVoiceChat", "2023-11-01"),
        ("GetVoiceChatTask", "2024-12-01"),
        ("GetVoiceChatTask", "2024-06-01"),
        ("GetVoiceChatTask", "2023-11-01"),
        ("DescribeVoiceChat", "2024-12-01"),
        ("DescribeVoiceChat", "2024-06-01"),
    ]

    attempts: list[Dict[str, Any]] = []
    for action, version in candidates:
        try:
            raw = await _call_rtc_openapi(action, version, body)
            return {"ok": True, "action": action, "version": version, "raw": raw}
        except HTTPException as e:
            attempts.append({"action": action, "version": version, "error": e.detail})

    raise HTTPException(status_code=502, detail={"ok": False, "attempts": attempts})


@router.get("/task/status", response_model=Dict[str, Any])
async def get_task_status_get(app_id: str, room_id: str, task_id: str):
    """GET 版本：便于浏览器直接访问调试"""
    req = TaskStatusRequest(app_id=app_id, room_id=room_id, task_id=task_id)
    return await get_task_status(req)


@router.post("/interrupt", response_model=GenericResponse)
async def interrupt(req: InterruptRequest) -> GenericResponse:
    now = time.time()
    session = _active_sessions.get(req.task_id)
    if session is not None:
        if now - session.last_interrupt_time < float(settings.VOLC_VOICE_INTERRUPT_MIN_INTERVAL_SECONDS):
            session.last_interrupt_time = now
            session.last_user_active_time = max(session.last_user_active_time, now)
            session.silence_count = 0
            session.next_prompt_time = max(session.next_prompt_time, now + 3)
            return GenericResponse(ok=True, raw={"Result": "skipped", "Reason": "min_interval"})
        if now < session.ai_speaking_until + float(settings.VOLC_VOICE_INTERRUPT_GRACE_SECONDS):
            session.last_interrupt_time = now
            session.last_user_active_time = now
            session.silence_count = 0
            session.next_prompt_time = max(session.next_prompt_time, now + 3)
            return GenericResponse(ok=True, raw={"Result": "skipped", "Reason": "grace"})

    body = {
        "AppId": req.app_id,
        "RoomId": req.room_id,
        "TaskId": req.task_id,
        "Command": "Interrupt",
    }
    raw = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)
    if session is not None:
        session.last_interrupt_time = now
        session.last_user_active_time = now
        session.silence_count = 0
        session.next_prompt_time = max(session.next_prompt_time, now + 3)
    return GenericResponse(ok=True, raw=raw)


@router.post("/tts/external", response_model=GenericResponse)
async def external_tts(req: ExternalTTSRequest) -> GenericResponse:
    """让 AI 播报自定义文本（ExternalTextToSpeech）"""
    if not req.message:
        raise HTTPException(status_code=400, detail="message is required")
    if len(req.message) > 200:
        raise HTTPException(status_code=400, detail="message length must be <= 200 chars")
    if req.interrupt_mode not in (1, 2, 3):
        raise HTTPException(status_code=400, detail="interrupt_mode must be 1, 2, or 3")

    body = {
        "AppId": req.app_id,
        "RoomId": req.room_id,
        "TaskId": req.task_id,
        "Command": "ExternalTextToSpeech",
        "Message": req.message,
        "InterruptMode": req.interrupt_mode,
    }
    raw = await _call_rtc_openapi("UpdateVoiceChat", "2024-12-01", body)

    now = time.time()
    session = _active_sessions.get(req.task_id)
    if session is not None:
        session.ai_speaking_until = max(session.ai_speaking_until, now + _estimate_tts_seconds(req.message))
        session.silence_count = 0
        session.next_prompt_time = max(session.next_prompt_time, now + 3)
    return GenericResponse(ok=True, raw=raw)


@router.post("/activity/ping", response_model=Dict[str, Any])
async def activity_ping(req: ActivityPingRequest) -> Dict[str, Any]:
    session = _active_sessions.get(req.task_id)
    if session is None:
        return {"ok": False, "error": "task_not_found"}

    now = time.time()
    role = (req.role or "user").strip().lower()
    if role in ("ai", "assistant", "bot"):
        dur = float(req.active_seconds) if req.active_seconds is not None else 0.0
        if dur > 0:
            session.ai_speaking_until = max(session.ai_speaking_until, now + dur)
        else:
            session.ai_speaking_until = max(session.ai_speaking_until, now)
    else:
        dur = float(req.active_seconds) if req.active_seconds is not None else 0.0
        if dur > 0:
            session.last_user_active_time = max(session.last_user_active_time, now + dur)
        else:
            session.last_user_active_time = max(session.last_user_active_time, now)

    session.silence_count = 0
    session.next_prompt_time = max(session.next_prompt_time, now + 1)
    return {"ok": True}


@router.post("/stop", response_model=GenericResponse)
async def stop(req: StopRequest) -> GenericResponse:
    body = {
        "AppId": req.app_id,
        "RoomId": req.room_id,
        "TaskId": req.task_id,
    }
    raw = await _call_rtc_openapi("StopVoiceChat", "2024-12-01", body)
    
    # 通话结束：停止会话并触发摘要写入，避免静默监控继续发送
    if req.task_id in _active_sessions:
        session = _active_sessions[req.task_id]
        session.is_active = False
        asyncio.create_task(_summarize_and_write_memory(req.task_id))
    
    return GenericResponse(ok=True, raw=raw)


@router.post("/memory/session/add", response_model=Dict[str, Any])
async def add_memory_session(req: AddMemorySessionRequest) -> Dict[str, Any]:
    """手动添加会话记忆（修复 404）"""
    if not req.messages:
        return {"ok": False, "msg": "No messages provided"}

    # 构造对话文本
    chat_history = ""
    for m in req.messages:
        role_name = "用户" if m.role == "user" else "AI"
        chat_history += f"{role_name}: {m.content}\n"

    # 调用 LLM 生成摘要
    from app.services.chat_service import chat_service
    summary = await chat_service.generate_summary_text(chat_history)

    if not summary:
        return {"ok": False, "msg": "Failed to generate summary"}

    try:
        # 优先使用 AddSession 接口
        from app.routers.viking_session import add_session_to_viking

        # 转换消息格式
        messages = []
        for m in req.messages:
            messages.append({
                "role": m.role,
                "content": m.content,
            })

        res = await add_session_to_viking(
            messages=messages,
            user_id=req.user_id,
            assistant_id=req.assistant_id,
            session_id=req.session_id,  # 使用请求中的 session_id
        )
        return {"ok": True, "viking_res": res}

    except Exception as e:
        # 回退到 add_profile 方式
        try:
            from app.routers.memory import _get_viking_collection
            collection = _get_viking_collection()
            if collection:
                import json
                memory_info = {
                    "user_profile": json.dumps(
                        {"对话摘要": summary, "时间": f"{req.user_id}的对话记录"},
                        ensure_ascii=False,
                    )
                }
                res = collection.add_profile(
                    profile_type=settings.VOLC_VIKING_MEMORY_TYPE,
                    memory_info=memory_info,
                    user_id=req.user_id,
                    assistant_id=req.assistant_id,
                    is_upsert=True,
                )
                return {"ok": True, "viking_res": res}
            else:
                pass
        except Exception as e2:
            return {"ok": False, "error": str(e2)}

    return {"ok": False, "msg": "Viking not enabled or collection failed"}


@router.post("/save-memory/{task_id}", response_model=Dict[str, Any])
async def save_voice_chat_memory(task_id: str):
    """
    保存语音通话记忆到 Viking 记忆库
    基于官方推荐的 AddSession 接口
    """
    if task_id not in _active_sessions:
        return {"ok": False, "msg": f"Task {task_id} not found or already cleaned up"}
    
    session = _active_sessions.pop(task_id)  # 获取并移除会话
    
    if not session.transcripts:
        return {"ok": False, "msg": "No conversation transcripts found"}
    
    try:
        from app.routers.viking_session import add_session_to_viking
        
        # 转换转写格式为标准消息格式
        messages = []
        for transcript in session.transcripts:
            messages.append({
                "role": transcript["role"].lower(),
                "content": transcript["content"]
            })
        
        print(f"💾 保存通话记忆: TaskID={task_id}, 对话轮数={len(messages)}")
        
        # 使用 AddSession 接口写入记忆库
        res = await add_session_to_viking(
            messages=messages,
            user_id=session.target_user_id,
            assistant_id=session.agent_user_id,
            session_id=f"voice_chat_{task_id}"
        )
        
        print(f"✅ 通话记忆保存成功: {res.get('data', {}).get('session_id', 'N/A')}")
        return {
            "ok": True,
            "message": "Memory saved successfully",
            "session_id": res.get('data', {}).get('session_id'),
            "transcript_count": len(messages),
            "viking_response": res
        }
        
    except Exception as e:
        print(f"❌ 保存通话记忆失败: {str(e)}")
        return {"ok": False, "error": str(e)}


@router.get("/rtc/token")
async def get_rtc_token(room_id: str, user_id: str):
    token = _build_rtc_token(room_id, user_id)
    return {"token": token, "app_id": settings.VOLC_RTC_APP_ID}