"""应用配置"""
import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    # OpenAI/LLM API配置
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    MODEL_NAME: str = os.getenv("MODEL_NAME", "gpt-3.5-turbo")
    
    # 智谱 AI 配置
    ZHIPU_API_KEY: str = os.getenv("ZHIPU_API_KEY", "")

    # TRTC 配置（注意：SDKSecretKey 仅允许放在服务端）
    TRTC_SDK_APP_ID: int = int(os.getenv("TRTC_SDK_APP_ID", "0") or 0)
    TRTC_SDK_SECRET_KEY: str = os.getenv("TRTC_SDK_SECRET_KEY", "")
    TENCENTCLOUD_SECRET_ID: str = os.getenv("TENCENTCLOUD_SECRET_ID", "")
    TENCENTCLOUD_SECRET_KEY: str = os.getenv("TENCENTCLOUD_SECRET_KEY", "")
    TENCENTCLOUD_REGION: str = os.getenv("TENCENTCLOUD_REGION", "ap-guangzhou")

    # 火山引擎 OpenAPI（对话式 AI / RTC 智能体）
    VOLC_ACCESS_KEY_ID: str = os.getenv("VOLC_ACCESS_KEY_ID", "")
    VOLC_SECRET_KEY: str = os.getenv("VOLC_SECRET_KEY", "")
    VOLC_APP_KEY: str = os.getenv("VOLC_APP_KEY", "")  # 兼容旧配置（不推荐继续使用）
    VOLC_RTC_APP_ID: str = os.getenv("VOLC_RTC_APP_ID", "")
    VOLC_RTC_APP_KEY: str = os.getenv("VOLC_RTC_APP_KEY", "") or VOLC_APP_KEY
    VOLC_REGION: str = os.getenv("VOLC_REGION", "cn-north-1")

    # 实时对话式 AI：任务状态/错误回调（需要公网可访问 URL）
    VOLC_VOICECHAT_SERVER_MESSAGE_URL: str = os.getenv("VOLC_VOICECHAT_SERVER_MESSAGE_URL", "")
    VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE: str = os.getenv("VOLC_VOICECHAT_SERVER_MESSAGE_SIGNATURE", "")

    # 豆包端到端实时语音大模型（S2S）
    VOLC_S2S_APP_ID: str = os.getenv("VOLC_S2S_APP_ID", "")
    VOLC_S2S_TOKEN: str = os.getenv("VOLC_S2S_TOKEN", "")
    VOLC_S2S_OUTPUT_MODE: int = int(os.getenv("VOLC_S2S_OUTPUT_MODE", "0") or 0)
    VOLC_S2S_SUBTITLE_MODE: int = int(os.getenv("VOLC_S2S_SUBTITLE_MODE", "1") or 1)

    # 通话短期记忆（上下文管理，仅对 Ark/第三方 LLM 的 LLMConfig 生效；S2S 下部分能力可能无效）
    VOLC_VOICE_HISTORY_LENGTH: int = int(os.getenv("VOLC_VOICE_HISTORY_LENGTH", "6") or 6)

    # 语音通话交互参数（服务端防抖/静默提示）
    VOLC_VOICE_SILENCE_PROMPT_SECONDS: float = float(
        os.getenv("VOLC_VOICE_SILENCE_PROMPT_SECONDS", "15") or 15
    )
    VOLC_VOICE_INTERRUPT_GRACE_SECONDS: float = float(
        os.getenv("VOLC_VOICE_INTERRUPT_GRACE_SECONDS", "1.2") or 1.2
    )
    VOLC_VOICE_INTERRUPT_MIN_INTERVAL_SECONDS: float = float(
        os.getenv("VOLC_VOICE_INTERRUPT_MIN_INTERVAL_SECONDS", "0.4") or 0.4
    )

    # 三端合一（ASR+LLM+TTS）默认配置：偏低延迟、成本可控
    # ASR：流式语音识别（小模型，速度更快）
    VOLC_VOICE_TRADITIONAL_ASR_MODE: str = os.getenv("VOLC_VOICE_TRADITIONAL_ASR_MODE", "smallmodel")
    VOLC_VOICE_TRADITIONAL_ASR_CLUSTER: str = os.getenv(
        "VOLC_VOICE_TRADITIONAL_ASR_CLUSTER", "volcengine_streaming_common"
    )
    VOLC_VOICE_TRADITIONAL_ASR_RESOURCE_ID: str = os.getenv(
        "VOLC_VOICE_TRADITIONAL_ASR_RESOURCE_ID", "volc.bigasr.sauc.duration"
    )

    # LLM：火山方舟 ArkV3（优先用 ModelName；如果你有 EndPointId 则可覆盖）
    VOLC_VOICE_TRADITIONAL_LLM_MODE: str = os.getenv("VOLC_VOICE_TRADITIONAL_LLM_MODE", "ArkV3")
    VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME: str = os.getenv(
        "VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME", "doubao-seed-1-6-flash-250828"
    )
    VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID: str = os.getenv("VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID", "")
    VOLC_VOICE_TRADITIONAL_LLM_API_KEY: str = os.getenv("VOLC_VOICE_TRADITIONAL_LLM_API_KEY", "")
    VOLC_VOICE_TRADITIONAL_LLM_MAX_TOKENS: int = int(os.getenv("VOLC_VOICE_TRADITIONAL_LLM_MAX_TOKENS", "1024") or 1024)
    VOLC_VOICE_TRADITIONAL_LLM_TEMPERATURE: float = float(
        os.getenv("VOLC_VOICE_TRADITIONAL_LLM_TEMPERATURE", "0.7") or 0.7
    )

    # 快速回复：火山方舟 ArkV3（轻量模型，低延迟）
    VOLC_FAST_LLM_MODE: str = os.getenv("VOLC_FAST_LLM_MODE", "ArkV3")
    VOLC_FAST_LLM_MODEL_NAME: str = os.getenv(
        "VOLC_FAST_LLM_MODEL_NAME", "doubao-seed-1-6-flash-250828"
    )
    VOLC_FAST_LLM_ENDPOINT_ID: str = os.getenv("VOLC_FAST_LLM_ENDPOINT_ID", "")
    VOLC_FAST_LLM_API_KEY: str = os.getenv("VOLC_FAST_LLM_API_KEY", "")
    VOLC_FAST_LLM_MAX_TOKENS: int = int(os.getenv("VOLC_FAST_LLM_MAX_TOKENS", "120") or 120)
    VOLC_FAST_LLM_TEMPERATURE: float = float(
        os.getenv("VOLC_FAST_LLM_TEMPERATURE", "0.6") or 0.6
    )

    # TTS：语音合成（小模型，生成速度快）
    VOLC_VOICE_TRADITIONAL_TTS_APP_ID: str = os.getenv("VOLC_VOICE_TRADITIONAL_TTS_APP_ID", "")
    VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE: str = os.getenv(
        "VOLC_VOICE_TRADITIONAL_TTS_VOICE_TYPE", "zh_male_wennuanahu_moon_bigtts"
    )
    VOLC_VOICE_TRADITIONAL_TTS_RESOURCE_ID: str = os.getenv(
        "VOLC_VOICE_TRADITIONAL_TTS_RESOURCE_ID", "volc.service_type.10029"
    )
    VOLC_VOICE_TRADITIONAL_TTS_SPEED_RATIO: float = float(
        os.getenv("VOLC_VOICE_TRADITIONAL_TTS_SPEED_RATIO", "1.0") or 1.0
    )

    # 通话长期记忆（Viking 记忆库）
    VOLC_VIKING_ENABLE: bool = os.getenv("VOLC_VIKING_ENABLE", "False").lower() == "true"
    VOLC_VIKING_API_KEY: str = os.getenv("VOLC_VIKING_KEY", "") or os.getenv("MEMORY_API_KEY", "")
    VOLC_VIKING_DOMAIN: str = os.getenv("VOLC_VIKING_DOMAIN", "")
    VOLC_VIKING_SERVICE: str = os.getenv("VOLC_VIKING_SERVICE", "air")
    VOLC_VIKING_REGION: str = os.getenv("VOLC_VIKING_REGION", "cn-north-1")
    VOLC_VIKING_COLLECTION_NAME: str = os.getenv("VOLC_VIKING_COLLECTION_NAME", "")
    VOLC_VIKING_PROJECT_NAME: str = os.getenv("VOLC_VIKING_PROJECT_NAME", "default")
    VOLC_VIKING_SCHEME: str = os.getenv("VOLC_VIKING_SCHEME", "https")
    VOLC_VIKING_MEMORY_TYPE: str = os.getenv("VOLC_VIKING_MEMORY_TYPE", "")
    VOLC_VIKING_LIMIT: int = int(os.getenv("VOLC_VIKING_LIMIT", "3") or 3)
    VOLC_VIKING_SCORE: float = float(os.getenv("VOLC_VIKING_SCORE", "0.7") or 0.7)
    VOLC_VIKING_TRANSITION_WORDS: str = os.getenv("VOLC_VIKING_TRANSITION_WORDS", "")
    
    # 数据库
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./medical_assistant.db")
    
    # JWT
    SECRET_KEY: str = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7天
    
    # 应用
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"
    
    # 定时器配置（秒）
    TIMER_FIRST_TIMEOUT: int = 60  # 第一次超时60秒
    TIMER_INCREMENT: int = 30  # 每次增加30秒
    TIMER_MAX_TIMEOUT: int = 180  # 最大超时时间
    
    # 危机关键词
    CRISIS_KEYWORDS: list = [
        "自杀", "想死", "结束生命", "不想活", "自伤", "割腕",
        "跳楼", "上吊", "服药", "想消失", "活着没意思"
    ]
    
    # 危机热线
    CRISIS_HOTLINES = {
        "zh-CN": {
            "name": "北京心理危机研究与干预中心",
            "number": "010-82951332",
            "description": "24小时心理援助热线"
        },
        "default": {
            "name": "全国心理援助热线",
            "number": "400-161-9995",
            "description": "全国24小时心理援助"
        }
    }

    # 高德地图 API Key
    AMAP_API_KEY: str = os.getenv("AMAP_API_KEY", "")

settings = Settings()
