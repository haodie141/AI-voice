    @app.post("/sessions/audio/chunk")
    def sessions_audio_chunk():
        body = request.get_json(silent=True) or {}
        session_id = str(body.get("session_id") or "").strip()
        if not session_id:
            return jsonify({"error": "session_id required"}), 400

        utterance_id = body.get("utterance_id")
        try:
            utt_id_i = int(utterance_id) if utterance_id is not None else None
        except Exception:
            utt_id_i = None

        pcm_b64 = body.get("pcm16_base64") or body.get("data_base64")
        if not pcm_b64:
            return jsonify({"error": "pcm16_base64 required"}), 400

        try:
            raw = base64.b64decode(str(pcm_b64), validate=True)
        except Exception as e:
            return jsonify({"error": f"base64_decode_failed: {e}"}), 400

        if not raw:
            return jsonify({"error": "empty_audio"}), 400

        try:
            sample_rate = int(body.get("sample_rate") or 16000)
        except Exception:
            sample_rate = 16000

        try:
            channels = int(body.get("channels") or 1)
        except Exception:
            channels = 1

        chunk_seq = body.get("chunk_seq")
        chunk_ts_ms = body.get("chunk_ts_ms")

        audio_dir = _audio_dir_for_session(session_id)
        audio_dir.mkdir(parents=True, exist_ok=True)
        pcm_path = audio_dir / (f"audio_{utt_id_i}.pcm" if utt_id_i is not None else "audio.pcm")

        lock = _get_audio_lock(session_id)
        with lock:
            reset = _truthy(body.get("reset"))
            try:
                seq_i = int(chunk_seq) if chunk_seq is not None else None
            except Exception:
                seq_i = None
            if seq_i == 0:
                reset = True

            if reset:
                try:
                    with open(pcm_path, "wb") as f:
                        f.write(b"")
                except Exception as e:
                    return jsonify({"error": f"reset_pcm_failed: {e}", "session_id": session_id, "pcm_path": str(pcm_path)}), 500

            with open(pcm_path, "ab") as f:
                f.write(raw)

            meta = dict(audio_meta_by_session.get(session_id) or {})
            meta["session_id"] = session_id
            meta["sample_rate"] = sample_rate
            meta["channels"] = channels
            meta["sample_format"] = "pcm_s16le"
            meta["updated_at"] = time.time()
            if utt_id_i is not None:
                utts = dict(meta.get("utterances") or {})
                utts[str(utt_id_i)] = {
                    "utterance_id": int(utt_id_i),
                    "pcm_path": str(pcm_path),
                    "sample_rate": sample_rate,
                    "channels": channels,
                    "updated_at": time.time(),
                }
                meta["utterances"] = utts
            else:
                meta["pcm_path"] = str(pcm_path)
            audio_meta_by_session[session_id] = meta

            try:
                total_bytes = pcm_path.stat().st_size
            except Exception:
                total_bytes = None

        return jsonify(
            {
                "ok": True,
                "session_id": session_id,
                "bytes_written": len(raw),
                "total_bytes": total_bytes,
                "chunk_seq": chunk_seq,
                "chunk_ts_ms": chunk_ts_ms,
                "utterance_id": utt_id_i,
                "reset": reset,
                "sample_rate": sample_rate,
                "channels": channels,
            }
        )