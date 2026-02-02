# 高德地图 MCP 集成指南

## 概述

本文档介绍如何在 AI-医疗助手项目中集成高德地图 MCP 功能，通过火山方舟的 Function Calling 能力实现地图相关功能。

## 功能特性

已集成的高德地图功能：

| 功能 | API 端点 | 描述 |
|------|---------|------|
| 地理编码 | `POST /api/fc/geocode` | 地址 → 经纬度 |
| 逆地理编码 | `POST /api/fc/reverse_geocode` | 经纬度 → 地址 |
| 搜索 POI | `POST /api/fc/search_poi` | 关键字搜索 |
| 周边搜索 | `POST /api/fc/search_around` | 周边搜索 POI |
| 驾车路线 | `POST /api/fc/driving_route` | 驾车路径规划 |
| 步行路线 | `POST /api/fc/walking_route` | 步行路径规划 |
| 公交路线 | `POST /api/fc/transit_route` | 公交路径规划 |
| 输入提示 | `POST /api/fc/input_tips` | 输入提示建议 |
| 距离计算 | `POST /api/fc/distance_calculate` | 计算距离 |

## 配置步骤

### 1. 配置高德地图 API Key

在 `backend/.env` 文件中添加：

```env
AMAP_API_KEY=1f82c304b8ec9ee6815c87cf827fdbbf
```

### 2. 安装依赖

确保已安装 `httpx`：

```bash
cd backend
pip install httpx
```

### 3. 启动后端服务

```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

## API 使用示例

### 1. 地理编码

将地址转换为经纬度坐标：

```bash
curl -X POST "http://localhost:8000/api/fc/geocode" \
  -H "Content-Type: application/json" \
  -d '{
    "address": "北京市朝阳区",
    "city": "北京"
  }'
```

**响应示例**：

```json
{
  "success": true,
  "data": {
    "formatted_address": "北京市朝阳区",
    "location": "116.443108,39.921454",
    "level": "区县",
    "adcode": "110105",
    "province": "北京市",
    "city": "北京市",
    "district": "朝阳区"
  }
}
```

### 2. 搜索 POI

根据关键字搜索兴趣点：

```bash
curl -X POST "http://localhost:8000/api/fc/search_poi" \
  -H "Content-Type: application/json" \
  -d '{
    "keywords": "医院",
    "city": "北京",
    "page_size": 10
  }'
```

**响应示例**：

```json
{
  "success": true,
  "data": {
    "count": 100,
    "pois": [
      {
        "name": "北京协和医院",
        "address": "北京市东城区东单帅府园1号",
        "location": "116.417532,39.912938",
        "tel": "010-69156699",
        "type": "医疗保健服务;综合医院"
      }
    ],
    "suggestion": []
  }
}
```

### 3. 驾车路线规划

规划驾车路线：

```bash
curl -X POST "http://localhost:8000/api/fc/driving_route" \
  -H "Content-Type: application/json" \
  -d '{
    "origin": "北京市朝阳区",
    "destination": "北京市海淀区",
    "strategy": 0
  }'
```

**响应示例**：

```json
{
  "success": true,
  "data": {
    "distance": 15234,
    "duration": 1800,
    "steps": [
      {
        "instruction": "向东行驶",
        "distance": 500,
        "duration": 60
      }
    ],
    "restriction": "",
    "tolls": [],
    "toll_distance": 0
  }
}
```

### 4. 周边搜索

在指定位置周围搜索：

```bash
curl -X POST "http://localhost:8000/api/fc/search_around" \
  -H "Content-Type: application/json" \
  -d '{
    "location": "116.443108,39.921454",
    "keywords": "药店",
    "radius": 2000
  }'
```

### 5. 获取所有工具定义

获取 Function Calling 工具定义（用于火山方舟集成）：

```bash
curl -X GET "http://localhost:8000/api/fc/tools"
```

**响应示例**：

```json
{
  "success": true,
  "tools": [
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
    }
    // ... 其他工具定义
  ]
}
```

## 集成到火山方舟语音对话

### 步骤 1：获取工具定义

调用 `GET /api/fc/tools` 获取所有可用的 Function Calling 工具定义。

### 步骤 2：在 StartVoiceChat 中声明工具

在调用火山方舟的 `StartVoiceChat` 接口时，将工具定义添加到 `LLMConfig.Tools` 中：

```json
{
  "LLMConfig": {
    "Tools": [
      {
        "type": "function",
        "function": {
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
      },
      {
        "type": "function",
        "function": {
          "name": "search_poi",
          "description": "根据关键字搜索兴趣点（POI）",
          "parameters": {
            "type": "object",
            "properties": {
              "keywords": {"type": "string", "description": "搜索关键字"},
              "city": {"type": "string", "description": "指定城市（可选）"}
            },
            "required": ["keywords"]
          }
        }
      }
      // ... 添加其他工具
    ]
  },
  "FunctionCallingConfig": {
    "ServerMessageUrl": "https://your-backend.com/api/volc/fc_callback",
    "ServerMessageSignature": "your_custom_signature"
  }
}
```

### 步骤 3：处理函数调用回调

创建回调接口 `POST /api/volc/fc_callback`，接收火山方舟的函数调用指令：

```python
from fastapi import APIRouter, Request
import httpx
import json

router = APIRouter(prefix="/api/volc", tags=["volc_fc"])

@router.post("/fc_callback")
async def fc_callback(request: Request):
    """处理火山方舟的 Function Calling 回调"""
    data = await request.json()

    message_type = data.get("Type")
    message = json.loads(data.get("Message", "{}"))

    if message_type == "information":
        # 函数调用通知
        event_type = message.get("event_type")
        function_name = message.get("function")
        tool_call_id = message.get("tool_call_id")
        print(f"收到函数调用通知: {function_name}, ToolCallID: {tool_call_id}")

        # 可选：播放安抚语
        # await play_assistant_message("正在为您查询，请稍候")

    elif message_type == "tool_calls":
        # 函数调用指令
        tool_calls = message.get("tool_calls", [])

        for tool_call in tool_calls:
            function_name = tool_call.get("function", {}).get("name")
            arguments = json.loads(tool_call.get("function", {}).get("arguments", "{}"))
            tool_call_id = tool_call.get("id")

            # 执行函数
            result = await execute_function(function_name, arguments)

            # 回传结果
            await send_function_result(tool_call_id, result)

    return {"status": "ok"}

async def execute_function(function_name: str, arguments: dict) -> dict:
    """执行指定的函数"""
    # 根据函数名调用对应的 API
    if function_name == "geocode":
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/api/fc/geocode",
                json=arguments
            )
            return response.json()
    elif function_name == "search_poi":
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8000/api/fc/search_poi",
                json=arguments
            )
            return response.json()
    # ... 其他函数

async def send_function_result(tool_call_id: str, result: dict):
    """将函数结果回传给火山方舟"""
    # 调用火山方舟的 UpdateVoiceChat 接口
    pass
```

### 步骤 4：测试验证

启动语音对话，尝试询问地图相关问题：

- "帮我查一下北京协和医院的位置"
- "从朝阳门到海淀区的医院怎么走"
- "我附近有哪些药店"

## 应用场景

### 1. 就医导航

用户询问医院位置时，AI 可以：
1. 搜索附近的医院
2. 提供导航路线
3. 查看周边设施（药店、停车场等）

### 2. 紧急求助

用户遇到紧急情况时，AI 可以：
1. 快速定位用户位置
2. 搜索最近的医院/急救中心
3. 提供导航路线

### 3. 心理咨询辅助

在心理咨询过程中，AI 可以：
1. 推荐附近的医疗机构
2. 查找心理健康中心
3. 提供交通路线

## 注意事项

### 1. API 限流

高德地图 API 有调用频率限制，请合理控制调用频率。

### 2. 错误处理

所有 API 调用都应该进行错误处理，避免因网络问题或 API 错误导致服务中断。

### 3. 隐私保护

用户的地理位置信息属于敏感数据，需要：
- 获得用户明确授权
- 不长期存储位置信息
- 遵守相关法律法规

### 4. 成本控制

高德地图 API 提供免费额度，超出后会产生费用。建议：
- 监控 API 调用量
- 设置调用频率限制
- 考虑缓存常用数据

## 故障排查

### 问题：API Key 未配置

**错误信息**：`高德地图 API Key 未配置`

**解决方案**：
1. 检查 `backend/.env` 文件是否存在
2. 确认 `AMAP_API_KEY` 已正确配置
3. 重启后端服务

### 问题：API 调用失败

**错误信息**：`高德地图 API 错误: xxx`

**解决方案**：
1. 检查网络连接
2. 确认 API Key 是否有效
3. 查看高德开放平台控制台的调用日志

### 问题：函数调用未触发

**可能原因**：
1. 工具定义未正确配置
2. 用户意图不明确
3. 模型未识别到需要调用函数

**解决方案**：
1. 检查 `StartVoiceChat` 中的 `LLMConfig.Tools` 配置
2. 优化工具描述，使其更清晰
3. 调整系统提示词，明确告诉模型何时调用工具

## 参考文档

- [火山方舟 Function Calling 文档](https://www.volcengine.com/docs/82379/1263481)
- [高德开放平台 API 文档](https://lbs.amap.com/api/)
- [MCP 官方文档](https://modelcontextprotocol.info/docs/)
- [Function Calling 和 MCP 研究文档](./Function-Calling-MCP-研究文档.md)

## 更新日志

- 2025-01-18：初始版本，集成高德地图 MCP 功能
