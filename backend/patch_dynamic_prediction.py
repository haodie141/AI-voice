
import os
import re

file_path = r"e:\hqyj\AI-医疗助手\backend\app\routers\volc_rtc_ai.py"

with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. 增强 _generate_prefetch 以支持预测逻辑
old_generate_prefetch = """    async def _generate_prefetch(seed_dict: Dict[str, str], history: List[Dict[str, str]]) -> None:
        session.prefetch_inflight = True
        try:
            from app.services.chat_service import chat_service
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
            print(f"DEBUG: [prefetch ready] candidates={list(session.prefetch_candidates.keys())}")
        except Exception as e:
            print(f"❌ [prefetch failed] {e}")
        finally:
            session.prefetch_inflight = False"""

new_generate_prefetch = """    async def _generate_prefetch(seed_dict: Dict[str, str], history: List[Dict[str, str]]) -> None:
        session.prefetch_inflight = True
        try:
            from app.services.chat_service import chat_service
            # 如果没有种子，说明是动态预测模式
            if not seed_dict:
                last_ai_msg = session.transcripts[-1]["content"] if session.transcripts and session.transcripts[-1]["role"] == "assistant" else ""
                if last_ai_msg:
                    print(f"🧠 [Prefetch] Predicting next user moves based on: '{last_ai_msg[:20]}...'")
                    predictions = await chat_service.predict_user_responses(ai_last_message=last_ai_msg, history=history)
                    if predictions:
                        for user_pred, ai_resp in predictions.items():
                            session.prefetch_candidates[user_pred] = ai_resp
                session.prefetch_created_at = time.time()
                if session.prefetch_candidates:
                    print(f"🎯 [Prefetch Prediction Ready] keys={list(session.prefetch_candidates.keys())}")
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
            print(f"DEBUG: [prefetch ready] candidates={list(session.prefetch_candidates.keys())}")
        except Exception as e:
            print(f"❌ [prefetch failed] {e}")
        finally:
            session.prefetch_inflight = False"""

# 2. 增强 _maybe_start_prefetch 始终开启预测
old_maybe_prefetch = """    def _maybe_start_prefetch(reply_text: str, history: List[Dict[str, str]]) -> None:
        if not _PREFETCH_ENABLE:
            return
        if not _should_prefetch(reply_text):
            return
        seeds = _build_prefetch_seeds(reply_text)
        # 如果种子没变且未过期，不重复生成
        session.prefetch_candidates.clear()
        asyncio.create_task(_generate_prefetch(seeds, history))"""

new_maybe_prefetch = """    def _maybe_start_prefetch(reply_text: str, history: List[Dict[str, str]]) -> None:
        if not _PREFETCH_ENABLE:
            return
        
        # 1. 首先尝试基于规则的种子生成（针对特定关键词如“讲故事”）
        seeds = {}
        if _should_prefetch(reply_text):
            seeds = _build_prefetch_seeds(reply_text)
        
        # 无论是否有种子，都清理旧候选并启动生成任务
        # 如果 seeds 为空，_generate_prefetch 会自动进入“动态预测”模式
        session.prefetch_candidates.clear()
        asyncio.create_task(_generate_prefetch(seeds, history))"""

if old_generate_prefetch in content:
    content = content.replace(old_generate_prefetch, new_generate_prefetch)
    print("✅ Enhanced _generate_prefetch with prediction logic.")

if old_maybe_prefetch in content:
    content = content.replace(old_maybe_prefetch, new_maybe_prefetch)
    print("✅ Enhanced _maybe_start_prefetch to always predict.")

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)

print("🚀 Dynamic Prediction optimization patch applied.")
