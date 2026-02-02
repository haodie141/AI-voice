#!/usr/bin/env python3
"""调试传统模式通话问题"""

import requests
import json
import time

def debug_traditional_mode():
    """调试传统模式启动和状态"""
    base_url = "http://127.0.0.1:8001/api/volc/ai"
    
    print("=== 调试传统模式通话问题 ===")
    
    # 1. 启动传统模式
    print("\n1. 启动传统模式语音对话...")
    start_url = f"{base_url}/start"
    
    start_payload = {
        "app_id": "6965df828253c4017162e353",  # 使用真实的 RTC APP ID
        "room_id": "debug_room_001",
        "target_user_id": "debug_user",
        "agent_user_id": "ai_assistant",
        "use_traditional_voice": True,  # 启用传统模式
        "welcome_message": "你好，我是你的AI心理咨询助手",
        "tts_voice_type": "zh_female_meilinvyou_moon_bigtts"
    }
    
    try:
        response = requests.post(start_url, json=start_payload)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            task_id = result.get("task_id")
            print(f"✅ 传统模式启动成功")
            print(f"   Task ID: {task_id}")
            
            # 检查响应详情
            raw_response = result.get("raw", {})
            print(f"\n📋 StartVoiceChat 响应详情:")
            print(json.dumps(raw_response, ensure_ascii=False, indent=2))
            
            return task_id
        else:
            print(f"❌ 传统模式启动失败")
            error_detail = response.json()
            print(f"错误详情: {json.dumps(error_detail, ensure_ascii=False, indent=2)}")
            return None
    except Exception as e:
        print(f"❌ 请求失败: {e}")
        return None

def check_task_status(task_id):
    """检查任务状态"""
    if not task_id:
        return
        
    base_url = "http://127.0.0.1:8001/api/volc/ai"
    status_url = f"{base_url}/task/status"
    
    print(f"\n2. 检查任务状态 (Task ID: {task_id})...")
    
    status_payload = {
        "app_id": "6965df828253c4017162e353",
        "room_id": "debug_room_001", 
        "task_id": task_id
    }
    
    try:
        response = requests.post(status_url, json=status_payload)
        if response.status_code == 200:
            result = response.json()
            print(f"✅ 任务状态查询成功")
            print(f"📋 任务状态详情:")
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"❌ 任务状态查询失败: {response.text}")
    except Exception as e:
        print(f"❌ 状态查询失败: {e}")

def check_room_users():
    """检查房间用户"""
    base_url = "http://127.0.0.1:8001/api/volc/ai"
    users_url = f"{base_url}/room/users"
    
    print(f"\n3. 检查房间用户...")
    
    try:
        response = requests.get(users_url, params={
            "app_id": "6965df828253c4017162e353",
            "room_id": "debug_room_001"
        })
        if response.status_code == 200:
            result = response.json()
            print(f"✅ 房间用户查询成功")
            print(f"📋 房间用户详情:")
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f"❌ 房间用户查询失败: {response.text}")
    except Exception as e:
        print(f"❌ 房间用户查询失败: {e}")

if __name__ == "__main__":
    # 调试传统模式
    task_id = debug_traditional_mode()
    
    if task_id:
        # 等待一段时间让任务初始化
        print("\n⏳ 等待任务初始化（5秒）...")
        time.sleep(5)
        
        # 检查任务状态
        check_task_status(task_id)
        
        # 检查房间用户
        check_room_users()
    
    print("\n=== 调试完成 ===")
    print("💡 如果任务启动成功但无声音，可能的原因：")
    print("1. AI智能体未成功加入RTC房间")
    print("2. ASR/LLM/TTS配置有误")
    print("3. 权限或认证问题")
    print("4. 网络连接问题")
