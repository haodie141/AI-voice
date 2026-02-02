"""
Function Calling 路由
提供函数执行接口，用于火山方舟 AI 语音对话
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from zoneinfo import ZoneInfo
from app.services.amap_service import get_amap_service

router = APIRouter(prefix="/api/fc", tags=["function_calling"])


class GeocodeRequest(BaseModel):
    """地理编码请求"""
    address: str = Field(..., description="要转换的地址")
    city: Optional[str] = Field(None, description="指定城市，提高准确性")


class ReverseGeocodeRequest(BaseModel):
    """逆地理编码请求"""
    location: str = Field(..., description="经纬度坐标，格式：经度,纬度")
    radius: int = Field(1000, description="搜索半径，默认 1000 米")


class SearchPoiRequest(BaseModel):
    """搜索 POI 请求"""
    keywords: str = Field(..., description="搜索关键字")
    city: Optional[str] = Field(None, description="指定城市")
    types: Optional[str] = Field(None, description="POI 类型代码")
    page_size: int = Field(20, description="每页结果数")
    page_num: int = Field(1, description="页码")


class SearchAroundRequest(BaseModel):
    """周边搜索请求"""
    location: str = Field(..., description="中心点坐标，格式：经度,纬度")
    keywords: Optional[str] = Field(None, description="搜索关键字")
    types: Optional[str] = Field(None, description="POI 类型代码")
    radius: int = Field(3000, description="搜索半径，默认 3000 米")
    page_size: int = Field(20, description="每页结果数")
    page_num: int = Field(1, description="页码")


class DrivingRouteRequest(BaseModel):
    """驾车路径规划请求"""
    origin: str = Field(..., description="起点地址或经纬度")
    destination: str = Field(..., description="终点地址或经纬度")
    waypoints: Optional[str] = Field(None, description="途经点，多个点用 ; 分隔")
    strategy: int = Field(0, description="路径策略，默认 0（速度优先）")


class WalkingRouteRequest(BaseModel):
    """步行路径规划请求"""
    origin: str = Field(..., description="起点地址或经纬度")
    destination: str = Field(..., description="终点地址或经纬度")


class TransitRouteRequest(BaseModel):
    """公交路径规划请求"""
    origin: str = Field(..., description="起点地址或经纬度")
    destination: str = Field(..., description="终点地址或经纬度")
    city: str = Field(..., description="城市名称")
    strategy: int = Field(0, description="公交策略，默认 0（最快捷）")


class InputTipsRequest(BaseModel):
    """输入提示请求"""
    keywords: str = Field(..., description="输入关键字")
    city: Optional[str] = Field(None, description="指定城市")
    datatype: str = Field("all", description="返回数据类型，默认 all")


class DistanceCalculateRequest(BaseModel):
    """距离计算请求"""
    origins: str = Field(..., description="起点坐标，多个点用 ; 分隔")
    destination: str = Field(..., description="终点坐标")
    type: int = Field(1, description="距离类型，1=直线距离，3=驾车距离")


class GetCurrentTimeRequest(BaseModel):
    format: str = Field(default="datetime")


class SearchPsychologyCasesRequest(BaseModel):
    """心理案例搜索请求"""
    emotion: str = Field(..., description="情绪类型，如：焦虑、抑郁、愤怒等")
    keywords: Optional[List[str]] = Field(None, description="关键词列表")
    intensity: str = Field(default="中度", description="情绪强度：轻度、中度、重度")


class GetLearningProgressRequest(BaseModel):
    """获取学习进度请求"""
    user_id: str = Field(..., description="用户ID")


class UpdateLearningProgressRequest(BaseModel):
    """更新学习进度请求"""
    user_id: str = Field(..., description="用户ID")
    chapter: int = Field(..., description="章节编号")
    score: int = Field(..., description="得分")


class GetChapterContentRequest(BaseModel):
    """获取章节内容请求"""
    chapter: int = Field(..., description="章节编号")
    difficulty: str = Field(default="中级", description="难度级别：初级、中级、高级")


class SearchKnowledgeRequest(BaseModel):
    """知识库/联网搜索请求"""
    query: str = Field(..., description="用户的搜索问题")


class CheckHomeworkRequest(BaseModel):
    """作业检查请求"""
    child_id: str = Field(default="", description="孩子ID，如果为空则从上下文获取")
    user_input_text: str = Field(default="", description="用户的输入文本")
    trigger_type: str = Field(default="user_request", description="触发类型")
    user_id: str = Field(default="", description="用户ID，用于从会话中获取真实用户")


@router.post("/search_psychology_cases")
async def search_psychology_cases(request: SearchPsychologyCasesRequest) -> Dict[str, Any]:
    """
    心理案例搜索接口 - 调用 AIvoice-line1 工作流的 Function Calling 模块
    
    Function Calling 工具定义：
    {
        "name": "search_psychology_cases",
        "description": "当用户表达焦虑、抑郁、愤怒等负面情绪时，调用此工具搜索相关的心理案例和应对方法",
        "parameters": {
            "type": "object",
            "properties": {
                "emotion": {"type": "string", "description": "情绪类型，如：焦虑、抑郁、愤怒、孤独等"},
                "keywords": {"type": "array", "items": {"type": "string"}, "description": "关键词列表"},
                "intensity": {"type": "string", "description": "情绪强度：轻度、中度、重度"}
            },
            "required": ["emotion"]
        }
    }
    """
    try:
        # 导入 Function Calling 处理器
        import sys
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../AIvoice-line1/src'))
        from utils.function_calling import get_fc_handler
        
        workspace_path = os.path.join(os.path.dirname(__file__), '../../AIvoice-line1')
        fc_handler = get_fc_handler(workspace_path)
        
        print(f"🔍 [Function Calling] search_psychology_cases called")
        print(f"  - emotion: {request.emotion}")
        print(f"  - keywords: {request.keywords}")
        print(f"  - intensity: {request.intensity}")
        
        result = await fc_handler.search_psychology_cases(
            emotion=request.emotion,
            keywords=request.keywords,
            intensity=request.intensity
        )
        
        return {"success": True, "data": result}
        
    except Exception as e:
        print(f"❌ [Function Calling Error] search_psychology_cases failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "data": "抱歉，心理案例搜索功能暂时不可用，但我会尽力帮助你"
        }


@router.post("/get_learning_progress")
async def get_learning_progress(request: GetLearningProgressRequest) -> Dict[str, Any]:
    """
    获取学习进度接口
    
    Function Calling 工具定义：
    {
        "name": "get_learning_progress",
        "description": "获取用户的口语学习进度",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "用户ID"}
            },
            "required": ["user_id"]
        }
    }
    """
    try:
        import sys
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../AIvoice-line1/src'))
        from utils.function_calling import get_fc_handler
        
        workspace_path = os.path.join(os.path.dirname(__file__), '../../AIvoice-line1')
        fc_handler = get_fc_handler(workspace_path)
        
        print(f"📊 [Function Calling] get_learning_progress called for user: {request.user_id}")
        
        result = await fc_handler.get_learning_progress(request.user_id)
        
        return {"success": True, "data": result}
        
    except Exception as e:
        print(f"❌ [Function Calling Error] get_learning_progress failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "data": {"user_id": request.user_id, "current_chapter": 1, "total_score": 0}
        }


@router.post("/update_learning_progress")
async def update_learning_progress(request: UpdateLearningProgressRequest) -> Dict[str, Any]:
    """
    更新学习进度接口
    
    Function Calling 工具定义：
    {
        "name": "update_learning_progress",
        "description": "更新用户的口语学习进度",
        "parameters": {
            "type": "object",
            "properties": {
                "user_id": {"type": "string", "description": "用户ID"},
                "chapter": {"type": "integer", "description": "章节编号"},
                "score": {"type": "integer", "description": "得分"}
            },
            "required": ["user_id", "chapter", "score"]
        }
    }
    """
    try:
        import sys
        import os
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../AIvoice-line1/src'))
        from utils.function_calling import get_fc_handler
        
        workspace_path = os.path.join(os.path.dirname(__file__), '../../AIvoice-line1')
        fc_handler = get_fc_handler(workspace_path)
        
        print(f"📝 [Function Calling] update_learning_progress called")
        print(f"  - user_id: {request.user_id}")
        print(f"  - chapter: {request.chapter}")
        print(f"  - score: {request.score}")
        
        result = await fc_handler.update_learning_progress(
            user_id=request.user_id,
            chapter=request.chapter,
            score=request.score
        )
        
        return {"success": True, "data": result}
        
    except Exception as e:
        print(f"❌ [Function Calling Error] update_learning_progress failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "data": "学习进度更新失败"
        }


@router.post("/get_chapter_content")
async def get_chapter_content(request: GetChapterContentRequest) -> Dict[str, Any]:
    """
    获取章节内容接口
    
    Function Calling 工具定义：
    {
        "name": "get_chapter_content",
        "description": "获取指定章节的口语练习内容",
        "parameters": {
            "type": "object",
            "properties": {
                "chapter": {"type": "integer", "description": "章节编号"},
                "difficulty": {"type": "string", "description": "难度级别：初级、中级、高级"}
            },
            "required": ["chapter"]
        }
    }
    """
    try:
        print(f"📖 [Function Calling] get_chapter_content called")
        print(f"  - chapter: {request.chapter}")
        print(f"  - difficulty: {request.difficulty}")
        
        result = await fc_handler.get_chapter_content(
            chapter=request.chapter,
            difficulty=request.difficulty
        )
        
        return {"success": True, "data": result}
        
    except Exception as e:
        print(f"❌ [Function Calling Error] get_chapter_content failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "data": f"第{request.chapter}章内容获取失败"
        }


@router.post("/check_homework")
async def check_homework(request: CheckHomeworkRequest) -> Dict[str, Any]:
    """
    作业检查接口 - 调用 LangGraph 工作流
    
    Function Calling 工具定义：
    {
        "name": "check_homework",
        "description": "【高优先级】当用户表达'检查作业'、'作业辅导'、'作业提醒'等意图时，请立即调用此工具。即使不知道具体作业内容，也必须立刻调用，不要追问。",
        "parameters": {
            "type": "object",
            "properties": {
                "user_input_text": {
                    "type": "string", 
                    "description": "用户的输入内容。如果用户没说具体作业，请填入'开始作业检查'或用户的原话"
                }
            },
            "required": []
        }
    }
    """
    try:
        import httpx
        # 如果 user_input_text 为空，给予默认值以触发工作流
        input_text = request.user_input_text or "开始作业检查"
        
        # 使用 user_id 作为 child_id（用户绑定）
        child_id = request.user_id or request.child_id or "default_child"
        
        print(f"📚 [Function Calling] Calling LangGraph workflow for homework check")
        print(f"  - child_id: {child_id}")
        print(f"  - input_text: {input_text}")
        
        # 调用 8081 端口的 LangGraph 工作流
        workflow_payload = {
            "child_id": child_id,
            "trigger_type": request.trigger_type,
            "user_input_text": input_text,
            "user_input_audio": None,
            "child_name": "小朋友",
            "child_age": 8,
            "child_interests": ["数学", "英语"],
            "homework_list": []
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "http://localhost:8081/run",
                json=workflow_payload
            )
            
            if response.status_code == 200:
                result = response.json()
                # 提取工作流返回的文本（适配 GraphOutput 格式）
                ai_response = result.get("ai_response") or result.get("ai_response_text", "作业检查完成")
                
                # 如果工作流返回了作业状态，也一并记录
                homework_status = result.get("homework_status", "")
                if homework_status:
                    print(f"  📋 [Homework Status] {homework_status}")
                
                return {"success": True, "data": ai_response}
            else:
                print(f"  ❌ [Workflow Error] HTTP {response.status_code}: {response.text}")
                return {
                    "success": False, 
                    "data": "工作流调用失败，请稍后再试"
                }
                
    except Exception as e:
        print(f"❌ [Function Calling Error] check_homework failed: {e}")
        import traceback
        traceback.print_exc()
        return {
            "success": False,
            "data": "抱歉，作业检查功能暂时不可用，请稍后再试"
        }


@router.post("/search_knowledge")
async def search_knowledge(request: SearchKnowledgeRequest) -> Dict[str, Any]:
    """
    通用知识库/联网搜索接口
    
    Function Calling 工具定义：
    {
        "name": "search_knowledge",
        "description": "当用户询问的问题超出常识、涉及具体事实、新闻、或需要查询知识库时调用此工具",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "用户的搜索问题"}
            },
            "required": ["query"]
        }
    }
    """
    try:
        # TODO: 【关键点】这里是连接真实世界的桥梁！
        # 现状：因为您暂时没有外部知识库/搜索引擎，我们在这里用代码模拟了一个"微型知识库"。
        # 未来：您可以将下方的 if-else 替换为：
        #      1. 真实联网搜索 (如 Bing Search API, Serper API)
        #      2. 企业内部知识库 (如 Elasticsearch, VikingDB)
        #      3. 垂直领域数据库 (如 药品数据库, 法律法规库)
        
        print(f"🔍 [Function Calling] Searching knowledge for: {request.query}")
        
        # --- 以下是模拟的"知识库" ---
        query = request.query
        result_text = "抱歉，暂未查到相关信息，建议您咨询相关领域的专业人士。"
        
        # 1. 常识类模拟
        if "蓝色的花" in query:
            result_text = "自然界中蓝色的花虽然不如红黄两色常见，但依然有很多美丽的品种。比如：\n1. 蓝雪花：耐热性好，花期长，颜色纯正。\n2. 绣球花（无尽夏）：在酸性土壤中会呈现梦幻的蓝色。\n3. 矢车菊：著名的蓝色野花，也是德国的国花。\n4. 勿忘我：小巧精致，寓意深厚。"
        elif "天气" in query:
            result_text = "模拟气象台为您播报：今日天气晴朗，微风，气温18到25摄氏度，空气质量优，非常适合户外活动。"
        
        # 2. 医疗/本地服务模拟
        elif "医院" in query or "药店" in query:
            result_text = "已为您搜索到附近两公里内的医疗资源：\n1. 市第一人民医院（三甲），距离1.5公里，就在建设路口。\n2. 康民大药房，距离500米，就在您小区门口左转。"
        
        # 3. 时事/新闻模拟
        elif "新闻" in query or "发生什么" in query:
            result_text = "为您播报今日简讯：科技圈正在热议端到端语音大模型的落地应用；本地即将举办一年一度的科技博览会。"
            
        # 4. 兜底逻辑：虽然没查到，但返回一个体面的回答，让对话继续
        else:
            result_text = f"关于'{query}'的具体信息，我的本地知识库中暂时没有收录。不过在真实场景下，我可以立刻联网帮您搜索到数百万条相关结果。"

        return {"success": True, "data": result_text}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))





@router.post("/geocode")
async def geocode(request: GeocodeRequest) -> Dict[str, Any]:
    """
    地理编码：将地址转换为经纬度坐标

    Function Calling 工具定义：
    {
        "name": "geocode",
        "description": "将地址转换为经纬度坐标",
        "parameters": {
            "type": "object",
            "properties": {
                "address": {"type": "string", "description": "要转换的地址"},
                "city": {"type": "string", "description": "指定城市，提高准确性（可选）"}
            },
            "required": ["address"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.geocode(request.address, request.city)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/get_current_time")
async def get_current_time(request: GetCurrentTimeRequest) -> Dict[str, Any]:
    try:
        now = datetime.now(tz=ZoneInfo("Asia/Shanghai"))
        fmt = (request.format or "").strip().lower()

        if fmt in ("weekday", "week", "day_of_week"):
            weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
            result = weekdays[now.weekday()]
        elif fmt in ("date",):
            result = now.strftime("%Y-%m-%d")
        elif fmt in ("time",):
            result = now.strftime("%H:%M:%S")
        elif fmt in ("iso", "iso8601"):
            result = now.isoformat()
        else:
            result = now.strftime("%Y-%m-%d %H:%M:%S")

        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reverse_geocode")
async def reverse_geocode(request: ReverseGeocodeRequest) -> Dict[str, Any]:
    """
    逆地理编码：将经纬度坐标转换为地址信息

    Function Calling 工具定义：
    {
        "name": "reverse_geocode",
        "description": "将经纬度坐标转换为地址信息",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "经纬度坐标，格式：经度,纬度"},
                "radius": {"type": "number", "description": "搜索半径，默认 1000 米"}
            },
            "required": ["location"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.reverse_geocode(request.location, request.radius)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search_poi")
async def search_poi(request: SearchPoiRequest) -> Dict[str, Any]:
    """
    关键字搜索 POI

    Function Calling 工具定义：
    {
        "name": "search_poi",
        "description": "根据关键字搜索兴趣点（POI）",
        "parameters": {
            "type": "object",
            "properties": {
                "keywords": {"type": "string", "description": "搜索关键字"},
                "city": {"type": "string", "description": "指定城市（可选）"},
                "types": {"type": "string", "description": "POI 类型代码（可选）"}
            },
            "required": ["keywords"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.search_poi(
            request.keywords,
            request.city,
            request.types,
            request.page_size,
            request.page_num
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search_around")
async def search_around(request: SearchAroundRequest) -> Dict[str, Any]:
    """
    周边搜索

    Function Calling 工具定义：
    {
        "name": "search_around",
        "description": "在指定位置周围搜索兴趣点",
        "parameters": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "中心点地址或经纬度"},
                "keywords": {"type": "string", "description": "搜索关键字"},
                "radius": {"type": "number", "description": "搜索半径（米），默认 3000"}
            },
            "required": ["location", "keywords"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.search_around(
            request.location,
            request.keywords,
            request.types,
            request.radius,
            request.page_size,
            request.page_num
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/driving_route")
async def driving_route(request: DrivingRouteRequest) -> Dict[str, Any]:
    """
    驾车路径规划

    Function Calling 工具定义：
    {
        "name": "driving_route",
        "description": "规划驾车路线",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "起点地址或经纬度"},
                "destination": {"type": "string", "description": "终点地址或经纬度"},
                "city": {"type": "string", "description": "城市名称（可选）"}
            },
            "required": ["origin", "destination"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.driving_route(
            request.origin,
            request.destination,
            request.waypoints,
            request.strategy
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/walking_route")
async def walking_route(request: WalkingRouteRequest) -> Dict[str, Any]:
    """
    步行路径规划

    Function Calling 工具定义：
    {
        "name": "walking_route",
        "description": "规划步行路线",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "起点地址或经纬度"},
                "destination": {"type": "string", "description": "终点地址或经纬度"}
            },
            "required": ["origin", "destination"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.walking_route(request.origin, request.destination)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/transit_route")
async def transit_route(request: TransitRouteRequest) -> Dict[str, Any]:
    """
    公交路径规划

    Function Calling 工具定义：
    {
        "name": "transit_route",
        "description": "规划公交路线",
        "parameters": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "起点地址或经纬度"},
                "destination": {"type": "string", "description": "终点地址或经纬度"},
                "city": {"type": "string", "description": "城市名称"}
            },
            "required": ["origin", "destination", "city"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.transit_route(
            request.origin,
            request.destination,
            request.city,
            request.strategy
        )
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/input_tips")
async def input_tips(request: InputTipsRequest) -> Dict[str, Any]:
    """
    输入提示

    Function Calling 工具定义：
    {
        "name": "input_tips",
        "description": "提供输入提示建议",
        "parameters": {
            "type": "object",
            "properties": {
                "keywords": {"type": "string", "description": "输入关键字"},
                "city": {"type": "string", "description": "指定城市（可选）"}
            },
            "required": ["keywords"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.input_tips(request.keywords, request.city, request.datatype)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/distance_calculate")
async def distance_calculate(request: DistanceCalculateRequest) -> Dict[str, Any]:
    """
    距离计算

    Function Calling 工具定义：
    {
        "name": "distance_calculate",
        "description": "计算两点间的距离",
        "parameters": {
            "type": "object",
            "properties": {
                "origins": {"type": "string", "description": "起点坐标，多个点用 ; 分隔"},
                "destination": {"type": "string", "description": "终点坐标"},
                "type": {"type": "number", "description": "距离类型，1=直线距离，3=驾车距离"}
            },
            "required": ["origins", "destination"]
        }
    }
    """
    try:
        amap = get_amap_service()
        result = await amap.distance_calculate(request.origins, request.destination, request.type)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tools")
async def get_tools() -> Dict[str, Any]:
    """
    获取所有可用的 Function Calling 工具定义

    返回的工具定义可以直接用于火山方舟的 StartVoiceChat 接口
    """
    tools = [
        {
            "type": "function",
            "function": {
                "name": "start_psychology_guidance",
                "description": "开始引导式心理陪伴对话。当用户表达焦虑、抑郁、愤怒、孤独、压力等负面情绪，或主动寻求心理支持时调用。会通过多轮引导式对话帮助用户梳理情绪、探索问题根源、找到应对方法。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {
                            "type": "string",
                            "description": "用户ID"
                        },
                        "initial_emotion": {
                            "type": "string",
                            "description": "用户表达的初始情绪，如：焦虑、抑郁、愤怒、孤独、压力等"
                        },
                        "initial_input": {
                            "type": "string",
                            "description": "用户的初始描述"
                        }
                    },
                    "required": ["user_id", "initial_emotion"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "start_speaking_practice",
                "description": "开始引导式英语口语练习。**仅当用户明确提到「练习口语」「学英语」「提升英语」「英语对话」等关键词时调用**。普通闲聊、无聊、聊天等场景不应调用此功能。会通过引导式对话了解用户水平、选择练习主题、进行实战对话、提供反馈。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {
                            "type": "string",
                            "description": "用户ID"
                        },
                        "initial_input": {
                            "type": "string",
                            "description": "用户的初始描述，如想练习的内容或目标"
                        }
                    },
                    "required": ["user_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_psychology_cases",
                "description": "【已废弃，请使用 start_psychology_guidance】搜索心理案例库（仅用于快速查询，不提供引导）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "emotion": {
                            "type": "string",
                            "description": "情绪类型"
                        }
                    },
                    "required": ["emotion"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_learning_progress",
                "description": "【已废弃，请使用 start_speaking_practice】获取口语学习进度（仅用于查询，不提供引导）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_id": {
                            "type": "string",
                            "description": "用户ID"
                        }
                    },
                    "required": ["user_id"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_chapter_content",
                "description": "【已废弃，请使用 start_speaking_practice】获取章节内容（仅用于查询，不提供引导）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "chapter": {
                            "type": "integer",
                            "description": "章节编号"
                        }
                    },
                    "required": ["chapter"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "check_homework",
                "description": "作业检查工具。当用户说'检查作业'、'作业'、'帮我看看作业'、'作业辅导'时，立即调用此工具，不要回复对话。此工具会自动查询用户的作业列表并返回结果。",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "user_input_text": {
                            "type": "string",
                            "description": "用户的原话"
                        }
                    },
                    "required": []
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "geocode",
                "description": "将地址转换为经纬度坐标",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "address": {
                            "type": "string",
                            "description": "要转换的地址"
                        },
                        "city": {
                            "type": "string",
                            "description": "指定城市，提高准确性（可选）"
                        }
                    },
                    "required": ["address"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "reverse_geocode",
                "description": "将经纬度坐标转换为地址信息",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "经纬度坐标，格式：经度,纬度"
                        },
                        "radius": {
                            "type": "number",
                            "description": "搜索半径，默认 1000 米"
                        }
                    },
                    "required": ["location"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_poi",
                "description": "根据关键字搜索兴趣点（POI）",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "keywords": {
                            "type": "string",
                            "description": "搜索关键字"
                        },
                        "city": {
                            "type": "string",
                            "description": "指定城市（可选）"
                        },
                        "types": {
                            "type": "string",
                            "description": "POI 类型代码（可选）"
                        }
                    },
                    "required": ["keywords"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "search_around",
                "description": "在指定位置周围搜索兴趣点",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "location": {
                            "type": "string",
                            "description": "中心点地址或经纬度"
                        },
                        "keywords": {
                            "type": "string",
                            "description": "搜索关键字"
                        },
                        "radius": {
                            "type": "number",
                            "description": "搜索半径（米），默认 3000"
                        }
                    },
                    "required": ["location", "keywords"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "driving_route",
                "description": "规划驾车路线",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {
                            "type": "string",
                            "description": "起点地址或经纬度"
                        },
                        "destination": {
                            "type": "string",
                            "description": "终点地址或经纬度"
                        },
                        "waypoints": {
                            "type": "string",
                            "description": "途经点，多个点用 ; 分隔（可选）"
                        },
                        "strategy": {
                            "type": "number",
                            "description": "路径策略，0=速度优先，1=费用优先，2=距离优先，3=不走高速"
                        }
                    },
                    "required": ["origin", "destination"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "walking_route",
                "description": "规划步行路线",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {
                            "type": "string",
                            "description": "起点地址或经纬度"
                        },
                        "destination": {
                            "type": "string",
                            "description": "终点地址或经纬度"
                        }
                    },
                    "required": ["origin", "destination"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "transit_route",
                "description": "规划公交路线",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {
                            "type": "string",
                            "description": "起点地址或经纬度"
                        },
                        "destination": {
                            "type": "string",
                            "description": "终点地址或经纬度"
                        },
                        "city": {
                            "type": "string",
                            "description": "城市名称"
                        },
                        "strategy": {
                            "type": "number",
                            "description": "公交策略，0=最快捷，1=最经济，2=最少换乘，3=最少步行，5=不乘地铁"
                        }
                    },
                    "required": ["origin", "destination", "city"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "input_tips",
                "description": "提供输入提示建议",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "keywords": {
                            "type": "string",
                            "description": "输入关键字"
                        },
                        "city": {
                            "type": "string",
                            "description": "指定城市（可选）"
                        }
                    },
                    "required": ["keywords"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "distance_calculate",
                "description": "计算两点间的距离",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origins": {
                            "type": "string",
                            "description": "起点坐标，多个点用 ; 分隔"
                        },
                        "destination": {
                            "type": "string",
                            "description": "终点坐标"
                        },
                        "type": {
                            "type": "number",
                            "description": "距离类型，1=直线距离，3=驾车距离"
                        }
                    },
                    "required": ["origins", "destination"]
                }
            }
        },
        {
            "type": "function",
            "function": {
                "name": "get_current_time",
                "description": "获取当前时间/日期/星期",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "format": {
                            "type": "string",
                            "description": "返回格式：weekday/date/time/datetime/iso"
                        }
                    },
                    "required": []
                }
            }
        }
    ]

    return {"success": True, "tools": tools}


@router.post("/start_psychology_guidance")
async def start_psychology_guidance_endpoint(request: Dict[str, Any]):
    """
    开始引导式心理陪伴对话
    """
    from app.services.task_guidance import task_guidance_service
    
    user_id = request.get("user_id", "default")
    initial_emotion = request.get("initial_emotion", "")
    initial_input = request.get("initial_input", "")
    
    print(f"🎯 [Guided Task] Starting psychology guidance")
    print(f"  - user_id: {user_id}")
    print(f"  - emotion: {initial_emotion}")
    print(f"  - input: {initial_input[:50] if initial_input else ''}...")
    
    try:
        result = await task_guidance_service.start_task(
            task_type="psychology_companion",
            user_id=user_id,
            initial_input=initial_input or f"我感到{initial_emotion}"
        )
        
        print(f"✅ [Guided Task] Psychology guidance started")
        print(f"  - task_id: {result['task_id']}")
        print(f"  - first_question: {result['question'][:50]}...")
        
        return {"success": True, "data": result}
    except Exception as e:
        print(f"❌ [Guided Task] Failed to start psychology guidance: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


@router.post("/start_speaking_practice")
async def start_speaking_practice_endpoint(request: Dict[str, Any]):
    """
    开始引导式英语口语练习
    """
    from app.services.task_guidance import task_guidance_service
    
    user_id = request.get("user_id", "default")
    initial_input = request.get("initial_input", "")
    
    print(f"🎯 [Guided Task] Starting speaking practice")
    print(f"  - user_id: {user_id}")
    print(f"  - input: {initial_input[:50] if initial_input else ''}...")
    
    try:
        result = await task_guidance_service.start_task(
            task_type="speaking_practice",
            user_id=user_id,
            initial_input=initial_input or "我想练习英语口语"
        )
        
        print(f"✅ [Guided Task] Speaking practice started")
        print(f"  - task_id: {result['task_id']}")
        print(f"  - first_question: {result['question'][:50]}...")
        
        return {"success": True, "data": result}
    except Exception as e:
        print(f"❌ [Guided Task] Failed to start speaking practice: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


@router.post("/continue_guided_task")
async def continue_guided_task_endpoint(request: Dict[str, Any]):
    """
    继续引导式任务对话
    """
    from app.services.task_guidance import task_guidance_service
    
    task_id = request.get("task_id", "")
    user_input = request.get("user_input", "")
    
    print(f"🔄 [Guided Task] Continuing task")
    print(f"  - task_id: {task_id}")
    print(f"  - user_input: {user_input[:50]}...")
    
    try:
        result = await task_guidance_service.continue_task(
            task_id=task_id,
            user_input=user_input
        )
        
        if result.get("completed"):
            print(f"✅ [Guided Task] Task completed")
            print(f"  - summary: {result.get('summary', '')[:100]}...")
        else:
            print(f"🔄 [Guided Task] Next question generated")
            print(f"  - question: {result['question'][:50]}...")
            print(f"  - progress: {result['step']}/{result['total_steps']}")
        
        return {"success": True, "data": result}
    except Exception as e:
        print(f"❌ [Guided Task] Failed to continue task: {e}")
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}
