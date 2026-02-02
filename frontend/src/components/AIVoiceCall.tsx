import React, { useState, useEffect, useRef, useCallback } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Mic, MicOff, Phone, Volume2, VolumeX, ChevronLeft } from 'lucide-react';
import useChatStore from '../store/chatStore';

interface AIVoiceCallProps {
  aiName?: string;
  onEndCall?: () => void;
}

const AIVoiceCall: React.FC<AIVoiceCallProps> = ({
  aiName = '心灯 AI',
  onEndCall = () => {},
}) => {
  const { currentSessionId, voiceCallStatus, setVoiceCallStatus } = useChatStore();
  const [isMuted, setIsMuted] = useState(false);
  const statusRef = useRef(voiceCallStatus);
  const isMutedRef = useRef(isMuted);
  
  // 同步状态到 Ref，避免 VAD 闭包旧值问题
  useEffect(() => {
    statusRef.current = voiceCallStatus;
  }, [voiceCallStatus]);

  useEffect(() => {
    isMutedRef.current = isMuted;
  }, [isMuted]);

  const [isSpeakerOn, setIsSpeakerOn] = useState(true);
  const [audioContextState, setAudioContextState] = useState<AudioContextState>('suspended');
  const [transcript, setTranscript] = useState('');
  const [aiText, setAiText] = useState('');
  const [error, setError] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const audioQueueRef = useRef<string[]>([]);
  const isProcessingQueueRef = useRef(false); // 播放锁，防止流式包处理竞态
  const isPlayingRef = useRef(false);
  const currentSourceRef = useRef<AudioBufferSourceNode | null>(null);
  const activeSourcesRef = useRef<Set<AudioBufferSourceNode>>(new Set()); // 追踪所有活动的音源
  const nextStartTimeRef = useRef<number>(0);
  const audioSampleRate = 24000; // 智谱 GLM-4-Voice 标准采样率
  const silenceTimerRef = useRef<NodeJS.Timeout | null>(null);
  const interruptCooldownRef = useRef<number>(0); // 打断冷却时间戳
  const INTERRUPT_COOLDOWN_MS = 500; // 打断后 500ms 内忽略音频数据
  const isProcessingInterruptRef = useRef(false); // 防止重复打断的状态锁
  const silenceDuration = 800; // 静音端点时间增加到 800ms，减少误触发（最佳实践）

  const statusText = {
    listening: '正在倾听...',
    thinking: '正在思考...',
    speaking: '正在说话...',
    idle: '准备中...',
    error: '连接失败',
  };

  // 停止播放并清空队列
  const stopPlayback = useCallback(() => {
    console.log('🛑 停止播放并清空队列');
    
    // 设置打断冷却时间
    interruptCooldownRef.current = Date.now() + INTERRUPT_COOLDOWN_MS;
    console.log(`⏰ 设置打断冷却: ${INTERRUPT_COOLDOWN_MS}ms`);
    
    // 停止所有活动的音源
    activeSourcesRef.current.forEach(source => {
      try {
        source.stop();
        source.disconnect();
      } catch (e) {
        console.error('停止音源失败:', e);
      }
    });
    activeSourcesRef.current.clear();
    
    if (currentSourceRef.current) {
      try {
        currentSourceRef.current.stop();
        currentSourceRef.current.disconnect();
      } catch (e) {
        console.error('停止当前音源失败:', e);
      }
      currentSourceRef.current = null;
    }
    
    audioQueueRef.current = [];
    isPlayingRef.current = false;
    nextStartTimeRef.current = 0; // 重置时间轴
    setVoiceCallStatus('listening');
    setAiText(prev => prev + '... [已打断]');
  }, [setVoiceCallStatus]);

  // 播放队列中的音频 (极致优化版)
  const playNextInQueue = useCallback(async () => {
    if (isProcessingQueueRef.current || audioQueueRef.current.length === 0) return;
    
    isProcessingQueueRef.current = true;

    try {
      if (!audioContextRef.current) {
        audioContextRef.current = new (window.AudioContext || (window as any).webkitAudioContext)({
          sampleRate: audioSampleRate // 强制指定上下文采样率
        });
        
        // 监听状态变化
        audioContextRef.current.onstatechange = () => {
          setAudioContextState(audioContextRef.current?.state || 'suspended');
        };
      }

      if (audioContextRef.current.state === 'suspended') {
        await audioContextRef.current.resume();
      }

      while (audioQueueRef.current.length > 0) {
        const base64Data = audioQueueRef.current.shift()!;
        if (!base64Data) continue;

        // 1. Base64 解码
        const binaryString = atob(base64Data);
        const bytes = new Uint8Array(binaryString.length);
        for (let i = 0; i < binaryString.length; i++) {
          bytes[i] = binaryString.charCodeAt(i);
        }

        let audioBuffer: AudioBuffer;
        
        // 2. 格式判定
        if (binaryString.startsWith('RIFF')) {
          // WAV 格式 (包含头信息)
          try {
            console.log('检测到 WAV 格式，准备解码...');
            audioBuffer = await audioContextRef.current.decodeAudioData(bytes.buffer.slice(0));
            console.log(`WAV 解码成功: 时长=${audioBuffer.duration}s`);
          } catch (e) {
            console.error('WAV 解码失败:', e);
            continue;
          }
        } else {
          // RAW PCM (Int16)
          console.log(`处理 RAW PCM: 字节数=${bytes.byteLength}`);
          const pcmDataLen = Math.floor(bytes.byteLength / 2) * 2;
          const int16Array = new Int16Array(bytes.buffer.slice(0, pcmDataLen));
          const float32Array = new Float32Array(int16Array.length);
          for (let i = 0; i < int16Array.length; i++) {
            float32Array[i] = int16Array[i] / 32768.0;
          }
          
          audioBuffer = audioContextRef.current.createBuffer(1, float32Array.length, audioSampleRate);
          audioBuffer.getChannelData(0).set(float32Array);
          console.log(`PCM Buffer 创建成功: 时长=${audioBuffer.duration}s`);
        }

        // 3. 调度播放
        const source = audioContextRef.current.createBufferSource();
        source.buffer = audioBuffer;
        source.connect(audioContextRef.current.destination);
        
        // 添加到活动音源集合
        activeSourcesRef.current.add(source);

        const currentTime = audioContextRef.current.currentTime;
        // 衔接计算：如果预定时间已过期，则从“现在+极小延迟”开始
        if (nextStartTimeRef.current < currentTime) {
          nextStartTimeRef.current = currentTime + 0.01;
        }

        const startTime = nextStartTimeRef.current;
        nextStartTimeRef.current += audioBuffer.duration;

        source.start(startTime);
        isPlayingRef.current = true;
        setVoiceCallStatus('speaking');

        source.onended = () => {
          // 从活动音源集合中移除
          activeSourcesRef.current.delete(source);
          if (audioQueueRef.current.length === 0 && audioContextRef.current && nextStartTimeRef.current <= audioContextRef.current.currentTime + 0.1) {
            isPlayingRef.current = false;
            setVoiceCallStatus('listening');
          }
        };
      }
    } catch (error) {
      console.error('音频播放链路异常:', error);
    } finally {
      isProcessingQueueRef.current = false;
      // 处理循环中新加入的包
      if (audioQueueRef.current.length > 0) {
        playNextInQueue();
      }
    }
  }, [setVoiceCallStatus, audioSampleRate]);

  // 初始化 WebSocket 和音频采集
  useEffect(() => {
    if (!currentSessionId) return;

    // 1. 定义录音和 VAD 逻辑 (放在最前面，确保 WebSocket 回调能找到它)
    async function startRecording() {
      console.log('VAD: [步骤1] 准备请求麦克风权限...');
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        console.log('VAD: [步骤2] 麦克风权限已获取，初始化分析器...');
        
        const audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
        const source = audioContext.createMediaStreamSource(stream);
        const analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        
        const bufferLength = analyser.frequencyBinCount;
        const dataArray = new Uint8Array(bufferLength);
        
        let lastSpeakTime = Date.now();
        let isSpeaking = false;
        const silenceDuration = 800; // 缩短静音检测时间，提高响应速度
        let dynamicThreshold = 45; // 稍微降低初始阈值，提高灵敏度
        let noiseFloor = 0;
        let sampleCount = 0;
        let consecutiveSpeakFrames = 0; // 连续说话帧数，用于防误触

        const mediaRecorder = new MediaRecorder(stream, { mimeType: 'audio/webm' });
        mediaRecorderRef.current = mediaRecorder;

        mediaRecorder.ondataavailable = (event) => {
          if (event.data.size > 0 && wsRef.current?.readyState === WebSocket.OPEN) {
            console.log('VAD: [数据包] 录音结束，发送大小:', event.data.size);
            const reader = new FileReader();
            reader.onload = () => {
              const base64data = (reader.result as string).split(',')[1];
              wsRef.current?.send(JSON.stringify({ type: 'audio', data: base64data }));
              wsRef.current?.send(JSON.stringify({ type: 'speech_end' }));
            };
            reader.readAsDataURL(event.data);
          }
        };

        const checkVAD = () => {
          // 检查 mediaRecorder 是否还存在，防止内存泄漏
          if (!mediaRecorderRef.current) return;

          // 如果被静音或者不在监听状态，跳过检测但继续循环
          if (isMutedRef.current || statusRef.current !== 'listening') {
            if (isSpeaking) {
              isSpeaking = false;
              if (mediaRecorderRef.current.state === 'recording') mediaRecorderRef.current.stop();
            }
            requestAnimationFrame(checkVAD);
            return;
          }
          
          analyser.getByteFrequencyData(dataArray);
          let sum = 0;
          for (let i = 0; i < bufferLength; i++) {
            sum += dataArray[i] * dataArray[i];
          }
          const rms = Math.sqrt(sum / bufferLength);
          const volume = rms;
          
          // 前 50 帧估算底噪
          if (sampleCount < 50) {
            sampleCount++;
            noiseFloor = (noiseFloor * (sampleCount - 1) + volume) / sampleCount;
            if (sampleCount === 50) {
              // 动态阈值上调 +5，提升抗底噪能力
              dynamicThreshold = Math.max(45, noiseFloor + 25);
              console.log(`VAD: [步骤3] 底噪估算完成: ${noiseFloor.toFixed(2)}, 动态阈值: ${dynamicThreshold.toFixed(2)}`);
            }
            requestAnimationFrame(checkVAD);
            return;
          }
          
          if (volume > dynamicThreshold) {
            consecutiveSpeakFrames++;
            // 降低连续帧要求，提高打断灵敏度
            if (consecutiveSpeakFrames > 1) { // 从 2 改为 1，更快响应
              if (!isSpeaking) {
                isSpeaking = true;
                console.log('🎤 VAD: 检测到人声! 音量:', volume.toFixed(2));
                
                // 如果正在播放音频，立即执行打断
                if (isPlayingRef.current || statusRef.current === 'speaking' || statusRef.current === 'thinking') {
                  // 检查是否正在处理打断，防止重复触发
                  if (isProcessingInterruptRef.current) {
                    console.log('⚠️ 正在处理打断，忽略重复触发');
                  } else {
                    isProcessingInterruptRef.current = true;
                    console.log('⚡ 正在播放或思考，触发立即打断');
                    stopPlayback();
                    if (wsRef.current?.readyState === WebSocket.OPEN) {
                      wsRef.current.send(JSON.stringify({ type: 'interrupt' }));
                      console.log('📤 已发送中断信号到后端');
                    }
                    // 1秒后重置状态锁
                    setTimeout(() => {
                      isProcessingInterruptRef.current = false;
                    }, 1000);
                  }
                }
                
                if (mediaRecorderRef.current.state === 'inactive') {
                  mediaRecorderRef.current.start();
                }
              }
              lastSpeakTime = Date.now();
            }
          } else {
            consecutiveSpeakFrames = 0;
            if (isSpeaking) {
              const idleTime = Date.now() - lastSpeakTime;
              if (idleTime > silenceDuration) {
                isSpeaking = false;
                console.log('🤐 VAD: 检测到静音，结束录音');
                if (mediaRecorderRef.current.state === 'recording') {
                  mediaRecorderRef.current.stop();
                }
              }
            }
          }
          
          requestAnimationFrame(checkVAD);
        };

        requestAnimationFrame(checkVAD);
        console.log('VAD: [步骤4] 监控循环已成功启动');
        setVoiceCallStatus('listening');
      } catch (error) {
        console.error('无法启动录音:', error);
        setError('麦克风权限被拒绝或不可用');
      }
    }

    // 2. 连接 WebSocket
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const isLocal = ['localhost', '127.0.0.1', '0.0.0.0'].includes(window.location.hostname);
    const host = isLocal ? `${window.location.hostname}:8080` : window.location.host;
    const wsUrl = `${protocol}//${host}/api/voice/ws/${currentSessionId}`;
    
    console.log('尝试连接 WebSocket:', wsUrl);
    wsRef.current = new WebSocket(wsUrl);

    wsRef.current.onopen = () => {
      console.log('WebSocket 已连接');
      setError(null);
      wsRef.current?.send(JSON.stringify({ type: 'start' }));
      startRecording(); // 这里现在可以安全调用了
    };

    wsRef.current.onclose = (event) => {
      console.log('WebSocket 已关闭:', event.code);
      if (!event.wasClean) {
        setError('通话连接意外中断，请重试');
        setVoiceCallStatus('idle');
      }
    };

    wsRef.current.onerror = (err) => {
      console.error('WebSocket 错误:', err);
      setError('无法连接到语音服务器');
      setVoiceCallStatus('idle');
    };

    wsRef.current.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.type === 'ping') {
        wsRef.current?.send(JSON.stringify({ type: 'pong' }));
        return;
      }
      if (message.type === 'status') {
        setVoiceCallStatus(message.status);
      } else if (message.type === 'transcript') {
        setTranscript(message.text);
        setAiText('');
      } else if (message.type === 'text_delta') {
        setAiText(prev => prev + message.text);
      } else if (message.type === 'audio_response') {
        // 检查是否在打断冷却期间
        if (Date.now() < interruptCooldownRef.current) {
          console.log(`🚫 打断冷却中，忽略音频数据`);
          return;
        }
        audioQueueRef.current.push(message.data);
        // 如果后端不发送 text_delta，可以取消下面这一行的注释
        // setAiText(prev => prev + message.text); 
        playNextInQueue();
      } else if (message.type === 'error') {
        console.error('AI 错误:', message.message);
      }
    };

    return () => {
      console.log('清理语音组件资源...');
      wsRef.current?.close();
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
        mediaRecorderRef.current.stop();
      }
      mediaRecorderRef.current = null;
    };
  }, [currentSessionId, setVoiceCallStatus]); // 移除 isMuted 和 playNextInQueue 以免导致重连

  const handleMuteToggle = () => {
    setIsMuted(!isMuted);
  };

  const handleSpeakerToggle = () => {
    setIsSpeakerOn(!isSpeakerOn);
  };

  // 模拟静音检测/手动触发（点击波纹触发识别，模拟心灯的逻辑）
  const handleRippleClick = () => {
    if (voiceCallStatus === 'listening') {
      wsRef.current?.send(JSON.stringify({ type: 'speech_end' }));
    }
  };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const resizeCanvas = () => {
      const size = Math.min(window.innerWidth, window.innerHeight) * 0.6;
      canvas.width = size;
      canvas.height = size;
    };

    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    let animationId: number;
    let time = 0;

    const animate = () => {
      if (!ctx || !canvas) return;

      // 仅在说话或听取时增加时间偏移，实现动画。其他状态下保持静止。
      const isAnimating = voiceCallStatus === 'speaking' || voiceCallStatus === 'listening';
      if (isAnimating) {
        time += 0.016;
      }
      
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const centerX = canvas.width / 2;
      const centerY = canvas.height / 2;
      const baseRadius = canvas.width * 0.15;

      // 动态强度：speaking 最强，listening 较强，thinking/idle 几乎不可见
      const intensity = voiceCallStatus === 'speaking' ? 1.5 : voiceCallStatus === 'listening' ? 1.0 : 0;
      const speed = voiceCallStatus === 'speaking' ? 2 : voiceCallStatus === 'listening' ? 1.2 : 0;

      // 绘制背景波纹
      for (let i = 0; i < 5; i++) {
        const offset = i * 0.5;
        // 如果不处于活动状态，sin 函数返回固定值，波纹静止
        const waveOffset = isAnimating ? Math.sin(time * speed + offset) * 20 * intensity : 0;
        const radius = baseRadius + waveOffset;
        const opacity = (0.3 - i * 0.05) * (intensity > 0 ? 1 : 0.2); // 非活动状态降低透明度

        ctx.beginPath();
        ctx.arc(centerX, centerY, radius + i * 30, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(147, 51, 234, ${opacity})`;
        ctx.lineWidth = 3;
        ctx.stroke();
      }

      // 中心脉冲
      const pulseOffset = isAnimating ? Math.sin(time * speed * 2) * 15 * intensity : 0;
      const pulseRadius = baseRadius + pulseOffset;
      const gradient = ctx.createRadialGradient(centerX, centerY, 0, centerX, centerY, Math.max(1, pulseRadius));
      
      const pulseOpacity = intensity > 0 ? 0.8 : 0.3;
      gradient.addColorStop(0, `rgba(168, 85, 247, ${pulseOpacity})`);
      gradient.addColorStop(0.5, `rgba(147, 51, 234, ${pulseOpacity * 0.5})`);
      gradient.addColorStop(1, 'rgba(126, 34, 206, 0)');

      ctx.beginPath();
      ctx.arc(centerX, centerY, pulseRadius, 0, Math.PI * 2);
      ctx.fillStyle = gradient;
      ctx.fill();

      // 说话或监听时的粒子效果
      if (isAnimating) {
        for (let i = 0; i < 8; i++) {
          const angle = (i / 8) * Math.PI * 2 + time * speed;
          const distance = baseRadius * 1.5 + Math.sin(time * speed * 3 + i) * 30 * intensity;
          const x = centerX + Math.cos(angle) * distance;
          const y = centerY + Math.sin(angle) * distance;
          const size = 4 + Math.sin(time * speed * 2 + i) * 2;

          ctx.beginPath();
          ctx.arc(x, y, size, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(168, 85, 247, ${0.6 + Math.sin(time * speed * 2 + i) * 0.3})`;
          ctx.fill();
        }
      }

      animationId = requestAnimationFrame(animate);
    };

    animate();

    return () => {
      cancelAnimationFrame(animationId);
      window.removeEventListener('resize', resizeCanvas);
    };
  }, [voiceCallStatus]);

  return (
    <div className="fixed inset-0 z-[100] bg-black/95 backdrop-blur-xl flex flex-col items-center p-8 overflow-hidden">
      {/* 返回按钮 */}
      <button 
        onClick={onEndCall}
        className="absolute top-6 left-6 p-2 text-white/60 hover:text-white hover:bg-white/10 rounded-full transition-colors z-50"
        title="返回"
      >
        <ChevronLeft size={28} />
      </button>

      {/* 音频激活提示层 */}
      {audioContextState === 'suspended' && (
        <motion.div 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="absolute inset-0 z-[110] bg-black/60 flex flex-col items-center justify-center p-6 text-center backdrop-blur-sm"
        >
          <div className="bg-purple-600/20 border border-purple-500/50 p-8 rounded-3xl max-w-xs shadow-2xl">
            <Volume2 className="w-12 h-12 text-purple-400 mx-auto mb-4 animate-pulse" />
            <h3 className="text-xl font-bold text-white mb-2">已开启静音保护</h3>
            <p className="text-purple-200/80 text-sm mb-6">为了符合浏览器安全策略，请点击下方按钮以听到 AI 的声音</p>
            <button
              onClick={async () => {
                try {
                  // 确保 AudioContext 已创建
                  if (!audioContextRef.current) {
                    audioContextRef.current = new (window.AudioContext || (window as any).webkitAudioContext)({
                      sampleRate: audioSampleRate
                    });
                    audioContextRef.current.onstatechange = () => {
                      setAudioContextState(audioContextRef.current?.state || 'suspended');
                    };
                  }
                  
                  // 激活 AudioContext
                  await audioContextRef.current.resume();
                  setAudioContextState('running');
                  console.log('音频系统已激活:', audioContextRef.current.state);
                } catch (e) {
                  console.error('激活音频失败:', e);
                }
              }}
              className="px-8 py-3 bg-purple-600 hover:bg-purple-500 text-white rounded-full font-bold transition-all transform hover:scale-105 active:scale-95 shadow-lg"
            >
              激活声音
            </button>
          </div>
        </motion.div>
      )}

      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="w-full max-w-lg flex flex-col items-center mt-12 flex-none"
      >
        <h1 className="text-3xl font-bold text-white mb-2">{aiName}</h1>
        <AnimatePresence mode="wait">
          <motion.p
            key={voiceCallStatus}
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9 }}
            className="text-lg text-purple-300 h-8 flex items-center justify-center"
          >
            {error || statusText[voiceCallStatus as keyof typeof statusText]}
          </motion.p>
        </AnimatePresence>
        
        {error && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="mt-2 px-6 py-2 bg-red-500/20 border border-red-500/50 rounded-lg text-red-200 text-sm max-w-xs mx-auto"
          >
            {error}
          </motion.div>
        )}
        
        {/* 文字显示区域 - 固定高度和自动滚动 */}
        <div className="mt-6 w-full px-6 h-40 overflow-y-auto custom-scrollbar flex flex-col-reverse flex-none">
          <AnimatePresence mode="popLayout">
            {aiText && (
              <motion.div
                key="ai-text"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="text-white text-lg leading-relaxed text-center"
              >
                {aiText}
              </motion.div>
            )}
            {transcript && (voiceCallStatus === 'thinking' || voiceCallStatus === 'listening') && (
              <motion.div
                key="transcript"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                className="text-white/40 text-base mb-2 italic text-center"
              >
                “{transcript}”
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        className="relative flex items-center justify-center flex-1 w-full min-h-0 overflow-hidden"
      >
        <canvas
          ref={canvasRef}
          className="max-w-full max-h-full object-contain"
          style={{ filter: 'drop-shadow(0 0 40px rgba(168, 85, 247, 0.5))' }}
        />
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-center gap-6 mb-8 flex-none"
      >
        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
          onClick={handleMuteToggle}
          className={`w-16 h-16 rounded-full flex items-center justify-center transition-colors ${
            isMuted
              ? 'bg-red-500/20 text-red-400 border-2 border-red-500'
              : 'bg-white/10 text-white border-2 border-white/20'
          }`}
          aria-label={isMuted ? 'Unmute' : 'Mute'}
        >
          {isMuted ? <MicOff size={24} /> : <Mic size={24} />}
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
          onClick={onEndCall}
          className="w-20 h-20 rounded-full bg-red-500 text-white flex items-center justify-center shadow-lg shadow-red-500/50"
          aria-label="End Call"
        >
          <Phone size={28} className="rotate-[135deg]" />
        </motion.button>

        <motion.button
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
          onClick={handleSpeakerToggle}
          className={`w-16 h-16 rounded-full flex items-center justify-center transition-colors ${
            isSpeakerOn
              ? 'bg-white/10 text-white border-2 border-white/20'
              : 'bg-gray-500/20 text-gray-400 border-2 border-gray-500'
          }`}
          aria-label={isSpeakerOn ? 'Speaker On' : 'Speaker Off'}
        >
          {isSpeakerOn ? <Volume2 size={24} /> : <VolumeX size={24} />}
        </motion.button>
      </motion.div>
    </div>
  );
};

export default AIVoiceCall;

