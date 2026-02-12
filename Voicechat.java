    // app端口代码
    private void startPcmRecordingIfNeeded() {
        if (!isInRoom || !hasSummonedAi) {
            return;
        }
        if (audioRecording) return;

        if (audioSessionActive && audioFinalized) {
            return;
        }

        if (ActivityCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            runOnUiThread(() -> Toast.makeText(MainActivity.this, "未授权麦克风权限，无法录音上传", Toast.LENGTH_SHORT).show());
            return;
        }

        try {
            int channelConfig = AudioFormat.CHANNEL_IN_MONO;
            int audioFormat = AudioFormat.ENCODING_PCM_16BIT;
            int minBuf = AudioRecord.getMinBufferSize(AUDIO_SAMPLE_RATE, channelConfig, audioFormat);
            int chunkSamples = (AUDIO_SAMPLE_RATE * AUDIO_CHUNK_MS) / 1000;
            int chunkBytes = chunkSamples * 2;
            int bufferBytes = Math.max(minBuf, chunkBytes * 2);

            try {
                audioRecord = new AudioRecord(
                        MediaRecorder.AudioSource.VOICE_COMMUNICATION,
                        AUDIO_SAMPLE_RATE,
                        channelConfig,
                        audioFormat,
                        bufferBytes
                );
            } catch (SecurityException se) {
                Log.e(TAG, "AudioRecord permission denied: " + se.getMessage());
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "录音失败：麦克风权限被拒绝", Toast.LENGTH_SHORT).show());
                audioRecord = null;
                return;
            }

            if (audioRecord.getState() != AudioRecord.STATE_INITIALIZED) {
                audioRecord.release();
                audioRecord = null;
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "录音初始化失败（麦克风可能被占用）", Toast.LENGTH_SHORT).show());
                return;
            }

            audioRecordStartMs = SystemClock.elapsedRealtime();
            audioChunkSeq = 0;
            audioRecording = true;
            audioSessionActive = true;
            audioFinalized = false;
            audioHasUploadedAnyChunk = false;
            audioUploadInFlight.set(0);
            currentUtteranceId = 0;
            lastFinalizedUtteranceId = -1;
            try {
                audioRecord.startRecording();
            } catch (SecurityException se) {
                Log.e(TAG, "startRecording permission denied: " + se.getMessage());
                runOnUiThread(() -> Toast.makeText(MainActivity.this, "录音启动失败：权限被拒绝", Toast.LENGTH_SHORT).show());
                stopPcmRecordingInternal();
                return;
            }

            audioThread = new Thread(() -> {
                byte[] buf = new byte[chunkBytes];
                final int preChunks = Math.max(0, CLIENT_VAD_PRE_MS / Math.max(1, AUDIO_CHUNK_MS));
                final long postMs = CLIENT_VAD_POST_MS;
                ArrayDeque<byte[]> preBuf = new ArrayDeque<>();
                boolean inSpeech = false;
                long lastVoiceTsMs = 0;
                int inSpeechUtteranceId = -1;
                while (audioRecording && audioRecord != null) {
                    int n = audioRecord.read(buf, 0, buf.length);
                    if (n <= 0) {
                        continue;
                    }
                    long tsMs = SystemClock.elapsedRealtime() - audioRecordStartMs;

                    int avgAbs = calcAvgAbsPcm16(buf, n);
                    boolean isVoice = avgAbs >= CLIENT_VAD_THRESHOLD;
                    byte[] chunkCopy = Arrays.copyOf(buf, n);

                    if (!inSpeech) {
                        preBuf.addLast(chunkCopy);
                        while (preBuf.size() > preChunks + 1) {
                            preBuf.pollFirst();
                        }
                        if (isVoice) {
                            inSpeech = true;
                            inSpeechUtteranceId = ++currentUtteranceId;
                            audioChunkSeq = 0;
                            lastVoiceTsMs = tsMs;
                            while (!preBuf.isEmpty()) {
                                byte[] c = preBuf.pollFirst();
                                uploadAudioChunk(c, c.length, tsMs, inSpeechUtteranceId);
                            }
                        }
                        continue;
                    }

                    if (isVoice) {
                        lastVoiceTsMs = tsMs;
                        uploadAudioChunk(chunkCopy, chunkCopy.length, tsMs, inSpeechUtteranceId);
                        continue;
                    }

                    if (tsMs - lastVoiceTsMs <= postMs) {
                        uploadAudioChunk(chunkCopy, chunkCopy.length, tsMs, inSpeechUtteranceId);
                        continue;
                    }

                    inSpeech = false;
                    if (inSpeechUtteranceId > 0) {
                        lastFinalizedUtteranceId = inSpeechUtteranceId;
                        finalizeAudioOnServer(inSpeechUtteranceId);
                    }
                    inSpeechUtteranceId = -1;
                    preBuf.clear();
                    preBuf.addLast(chunkCopy);
                }
            }, "pcm-uploader");
            audioThread.start();

            runOnUiThread(() -> Toast.makeText(MainActivity.this, "已开始录音上传(16k mono)", Toast.LENGTH_SHORT).show());
        } catch (Exception e) {
            Log.e(TAG, "startPcmRecordingIfNeeded failed: " + e.getMessage());
        }
    }