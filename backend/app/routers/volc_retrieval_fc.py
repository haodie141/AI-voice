"""
检索式 Function Calling 模块

特点：
- 无引导任务，只做单次检索
- 响应速度快（< 2秒）
- 适合简单查询场景
"""

import json
import os
from typing import Dict, Any, Optional

# 心理案例库（简化版）
PSYCHOLOGY_CASES = {
    "焦虑": [
        "案例1：小李是一名程序员，最近因为项目deadline压力很大，经常失眠。通过深呼吸和时间管理，他逐渐找回了节奏。",
        "案例2：小王考试前总是紧张到胃疼，后来学会了正念冥想，焦虑感明显减轻。"
    ],
    "抑郁": [
        "案例1：小张失恋后情绪低落，通过运动和朋友陪伴，慢慢走出了阴影。",
        "案例2：小陈工作不顺，感觉人生没意义，后来找到了新的兴趣爱好，重新燃起了希望。"
    ],
    "压力": [
        "案例1：小刘工作压力大，学会了拆解任务和优先级排序，压力明显减轻。",
        "案例2：小赵家庭和工作两头忙，通过合理分配时间，找到了平衡点。"
    ],
    "愤怒": [
        "案例1：小孙容易发火，通过情绪日记和冷静技巧，学会了控制情绪。",
        "案例2：小周被同事误解后很生气，后来通过沟通化解了矛盾。"
    ],
    "悲伤": [
        "案例1：小吴亲人去世后悲痛欲绝，通过悲伤辅导和时间疗愈，逐渐接受了现实。",
        "案例2：小郑宠物离世后难过，通过写信和纪念，找到了告别的方式。"
    ],
    "孤独": [
        "案例1：小钱独居感到孤独，通过参加社区活动，结识了新朋友。",
        "案例2：小秦工作忙碌没时间社交，后来加入了兴趣小组，找到了归属感。"
    ],
    "恐惧": [
        "案例1：小何害怕公开演讲，通过系统脱敏训练，克服了恐惧。",
        "案例2：小冯害怕黑暗，通过认知行为疗法，逐渐适应了。"
    ]
}


async def execute_retrieval_function(function_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """
    执行检索式函数
    
    Args:
        function_name: 函数名
        arguments: 函数参数
        
    Returns:
        执行结果
    """
    try:
        if function_name == "search_psychology_cases":
            return await _search_psychology_cases(arguments)
        elif function_name == "check_homework":
            return await _check_homework(arguments)
        elif function_name == "get_weather":
            return await _get_weather(arguments)
        else:
            return {
                "success": False,
                "error": f"Unknown function: {function_name}"
            }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


async def _search_psychology_cases(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """搜索心理案例"""
    emotion = arguments.get("emotion", "焦虑")
    keywords = arguments.get("keywords", "")
    
    cases = PSYCHOLOGY_CASES.get(emotion, [])
    if not cases:
        return {
            "success": False,
            "error": f"未找到 {emotion} 相关案例"
        }
    
    # 简单返回第一个案例
    result = cases[0]
    
    return {
        "success": True,
        "data": {
            "emotion": emotion,
            "case": result,
            "keywords": keywords
        }
    }


async def _check_homework(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """查询作业"""
    user_id = arguments.get("user_id", "default")
    
    # 模拟查询结果
    return {
        "success": True,
        "data": {
            "user_id": user_id,
            "homework_list": [
                {"subject": "数学", "status": "未完成", "deadline": "明天"},
                {"subject": "英语", "status": "已完成", "deadline": "今天"}
            ],
            "total": 2,
            "completed": 1
        }
    }


async def _get_weather(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """查询天气"""
    city = arguments.get("city", "北京")
    
    # 模拟天气数据
    return {
        "success": True,
        "data": {
            "city": city,
            "temperature": "15°C",
            "weather": "晴",
            "humidity": "60%",
            "wind": "东北风 3级"
        }
    }


def load_retrieval_fc_tools() -> list:
    """加载检索式 FC 工具配置"""
    config_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        "config",
        "retrieval_fc_tools.json"
    )
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ [Retrieval FC] Failed to load tools config: {e}")
        return []
