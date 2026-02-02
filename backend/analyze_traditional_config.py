#!/usr/bin/env python3
"""分析传统模式配置问题"""

import json
from app.config import settings

def analyze_traditional_config():
    """分析传统模式的完整配置"""
    print("=== 传统模式配置分析 ===")
    
    print("\n1. 基础配置检查:")
    print(f"   VOLC_ACCESS_KEY_ID: {settings.VOLC_ACCESS_KEY_ID[:10]}...")
    print(f"   VOLC_SECRET_KEY: {settings.VOLC_SECRET_KEY[:10]}...")
    print(f"   VOLC_REGION: {settings.VOLC_REGION}")
    print(f"   VOLC_RTC_APP_ID: {settings.VOLC_RTC_APP_ID}")
    print(f"   VOLC_RTC_APP_KEY: {settings.VOLC_RTC_APP_KEY[:10]}...")
    
    print("\n2. S2S Token 配置:")
    print(f"   VOLC_S2S_TOKEN: {settings.VOLC_S2S_TOKEN[:10]}...")
    
    print("\n3. 传统模式配置:")
    print(f"   VOLC_VOICE_TRADITIONAL_TTS_APP_ID: {settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID}")
    print(f"   VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME: {settings.VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME}")
    print(f"   VOLC_VOICE_TRADITIONAL_LLM_MODE: {settings.VOLC_VOICE_TRADITIONAL_LLM_MODE}")
    print(f"   VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID: {settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID}")
    print(f"   VOLC_VOICE_TRADITIONAL_LLM_MAX_TOKENS: {settings.VOLC_VOICE_TRADITIONAL_LLM_MAX_TOKENS}")
    print(f"   VOLC_VOICE_TRADITIONAL_LLM_TEMPERATURE: {settings.VOLC_VOICE_TRADITIONAL_LLM_TEMPERATURE}")
    print(f"   VOLC_VOICE_HISTORY_LENGTH: {settings.VOLC_VOICE_HISTORY_LENGTH}")
    
    print("\n4. 模拟传统模式配置生成:")
    
    # 模拟 ASRConfig
    asr_config = {
        "Provider": "volcano",
        "ProviderParams": {
            "Mode": "bigmodel",
            "AppId": settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID,
            "AccessToken": settings.VOLC_S2S_TOKEN,
            "ApiResourceId": "volc.seedasr.para",
            "StreamMode": 2,
        },
    }
    print(f"   ASRConfig: {json.dumps(asr_config, ensure_ascii=False, indent=4)}")
    
    # 模拟 LLMConfig
    llm_config = {
        "Mode": settings.VOLC_VOICE_TRADITIONAL_LLM_MODE,
        "MaxTokens": int(settings.VOLC_VOICE_TRADITIONAL_LLM_MAX_TOKENS),
        "Temperature": float(settings.VOLC_VOICE_TRADITIONAL_LLM_TEMPERATURE),
        "TopP": 0.3,
        "SystemMessages": ["你是一名专业的心理咨询师"],
        "HistoryLength": int(settings.VOLC_VOICE_HISTORY_LENGTH),
    }
    
    if settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID:
        llm_config["EndPointId"] = settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID
    else:
        llm_config["ModelName"] = settings.VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME
        
    print(f"   LLMConfig: {json.dumps(llm_config, ensure_ascii=False, indent=4)}")
    
    # 模拟 TTSConfig
    tts_config = {
        "Provider": "volcano_bidirection",
        "ProviderParams": {
            "app": {
                "appid": settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID,
                "token": settings.VOLC_S2S_TOKEN,
            },
            "audio": {
                "voice_type": "zh_female_meilinvyou_moon_bigtts",
                "speech_rate": 0,
            },
            "ResourceId": "volc.seedasr.sauc.duration",
            "Additions": {
                "enable_latex_tn": True,
                "disable_markdown_filter": True,
                "enable_language_detector": False,
            },
        },
    }
    print(f"   TTSConfig: {json.dumps(tts_config, ensure_ascii=False, indent=4)}")
    
    print("\n5. 配置问题诊断:")
    issues = []
    
    if not settings.VOLC_S2S_TOKEN:
        issues.append("❌ VOLC_S2S_TOKEN 未配置")
    
    if not settings.VOLC_VOICE_TRADITIONAL_TTS_APP_ID:
        issues.append("❌ VOLC_VOICE_TRADITIONAL_TTS_APP_ID 未配置")
        
    if not settings.VOLC_VOICE_TRADITIONAL_LLM_ENDPOINT_ID and not settings.VOLC_VOICE_TRADITIONAL_LLM_MODEL_NAME:
        issues.append("❌ LLM EndPointId 和 ModelName 都未配置")
        
    if settings.VOLC_VOICE_TRADITIONAL_LLM_MODE not in ["ArkV3", "ArkV2"]:
        issues.append(f"❌ LLM Mode 配置可能有误: {settings.VOLC_VOICE_TRADITIONAL_LLM_MODE}")
    
    if issues:
        print("   发现配置问题:")
        for issue in issues:
            print(f"   {issue}")
    else:
        print("   ✅ 基础配置看起来正常")
        
    print("\n6. 可能的解决方案:")
    print("   1. 检查 VOLC_S2S_TOKEN 是否有效")
    print("   2. 确认 LLM EndPointId 是否正确")
    print("   3. 验证 ASR/TTS AppId 权限")
    print("   4. 检查账号是否有传统模式权限")

if __name__ == "__main__":
    analyze_traditional_config()
