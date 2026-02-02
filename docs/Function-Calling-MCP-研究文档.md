# Function Calling 和 MCP 研究文档

## 一、核心概念

### 1.1 Function Calling（函数调用）

**定义**：火山方舟提供的功能，让 AI 能够识别用户意图并调用外部函数。

**工作流程**：
1. **声明函数**：在 `StartVoiceChat` 接口中通过 `LLMConfig.Tools` 声明可用函数
2. **识别意图**：AI 识别用户需要调用哪个函数
3. **下发指令**：系统通过回调下发函数调用通知和指令
4. **执行函数**：应用程序执行本地函数
5. **回传结果**：通过 `UpdateVoiceChat` 回传结果给 AI
6. **AI 回复**：AI 播报结果（可经 LLM 处理或直接播放）

**实现方式**：
- **服务端实现**：提供公网可访问的 URL 接收回调
- **客户端实现**：监听 RTC SDK 的 `onRoomBinaryMessageReceived` 回调

### 1.2 MCP（Model Context Protocol）

**定义**：Anthropic 提出的开放协议，用于连接 LLM 与外部数据源和工具。

**核心特点**：
- 统一协议标准，类似 AI 世界的"USB-C"接口
- 客户端-服务器架构
- 支持多种数据源和工具的标准化接入

**MCP Server**：提供工具/服务的服务器端
**MCP Host/Client**：使用工具的客户端应用

## 二、高德地图 MCP

### 2.1 功能特性

高德地图 MCP Server 提供以下功能：

| 类别 | 工具名称 | 功能描述 |
|------|---------|---------|
| 地理编码 | `geocode` | 地址 → 经纬度 |
| 地理编码 | `reverse_geocode` | 经纬度 → 地址 |
| 搜索 | `search_poi` | 关键字搜索 POI |
| 搜索 | `search_around` | 周边搜索 POI |
| 路径规划 | `driving_route` | 驾车路线规划 |
| 路径规划 | `walking_route` | 步行路线规划 |
| 路径规划 | `transit_route` | 公交路线规划 |
| 其他 | `input_tips` | 输入提示 |
| 其他 | `coordinate_convert` | 坐标系转换 |
| 其他 | `distance_calculate` | 距离计算 |

### 2.2 接入方式

#### 方式 1：SSE（Server-Sent Events）

```json
{
  "mcpServers": {
    "amap-amap-sse": {
      "url": "https://mcp.amap.com/sse?key=YOUR_API_KEY"
    }
  }
}
```

**特点**：
- 简单直接，适合快速部署
- 通过 HTTP SSE 连接
- 无需本地运行服务

#### 方式 2：Node.js I/O 模式

```json
{
  "mcpServers": {
    "amap-maps": {
      "command": "npx",
      "args": ["-y", "@amap/amap-maps-mcp-server"],
      "env": {
        "AMAP_MAPS_API_KEY": "YOUR_API_KEY"
      }
    }
  }
}
```

**特点**：
- 功能强大，适合复杂应用场景
- 本地运行 Node.js 服务
- 通过 stdio 通信

### 2.3 高德地图 API Key

**用户提供的 Key**：`1f82c304b8ec9ee6815c87cf827fdbbf`

**获取方式**：
1. 访问 https://console.amap.com/
2. 注册并登录账号
3. 创建应用并申请"Web 服务 API" Key

## 三、集成方案设计

### 3.1 架构对比

**Function Calling**：
- 火山方舟原生支持
- 适用于语音对话场景
- 需要自己实现函数逻辑

**MCP**：
- 通用协议标准
- 提供标准化工具接口
- 需要适配层将 MCP 转换为 Function Calling

### 3.2 集成策略

在 AI-医疗助手项目中，我们采用以下策略：

```
用户语音请求
    ↓
火山方舟 AI 识别意图
    ↓
Function Calling 调用本地函数
    ↓
本地函数调用高德地图 API
    ↓
返回结果给 AI
    ↓
AI 播报结果
```

**原因**：
1. 火山方舟原生支持 Function Calling，无需额外适配层
2. 直接调用高德地图 API，减少中间层延迟
3. 更好的性能和可控性

### 3.3 实现方案

#### 方案 A：直接调用高德地图 API（推荐）

**优点**：
- 性能最优，无中间层
- 完全可控
- 符合火山方舟最佳实践

**缺点**：
- 需要自己实现所有地图功能

#### 方案 B：通过 MCP Server 间接调用

**优点**：
- 复用 MCP Server 的功能
- 标准化接口

**缺点**：
- 需要运行 MCP Server
- 增加一层通信延迟
- 需要适配层

**推荐**：采用方案 A，直接调用高德地图 API

## 四、Function Calling 工具定义

### 4.1 地理编码工具

```json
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
```

### 4.2 搜索 POI 工具

```json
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
}
```

### 4.3 路径规划工具

```json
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
        "city": {
          "type": "string",
          "description": "城市名称（可选）"
        }
      },
      "required": ["origin", "destination"]
    }
  }
}
```

### 4.4 周边搜索工具

```json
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
}
```

## 五、实施步骤

### Step 1：配置高德地图 API Key

在 `backend/.env` 中添加：
```
AMAP_API_KEY=1f82c304b8ec9ee6815c87cf827fdbbf
```

### Step 2：创建高德地图服务模块

创建 `backend/app/services/amap_service.py`，封装高德地图 API 调用。

### Step 3：创建 Function Calling 路由

创建 `backend/app/routers/function_calling.py`，提供函数执行接口。

### Step 4：集成到语音对话

在 `StartVoiceChat` 接口中声明工具，在回调中处理函数调用。

### Step 5：测试验证

测试各个地图功能是否正常工作。

## 六、参考文档

- [火山方舟 Function Calling 文档](https://www.volcengine.com/docs/82379/1263481)
- [MCP 官方文档](https://modelcontextprotocol.info/docs/)
- [高德地图 MCP Server](https://lobehub.com/mcp/luozengchang-mcp-amap)
- [高德开放平台](https://lbs.amap.com/)
