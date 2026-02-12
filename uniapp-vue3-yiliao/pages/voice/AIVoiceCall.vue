<template>
  <view class="voice-page">
    <!-- Top Bar -->
    <view class="nav-header">
      <view class="nav-slot left">
        <view class="nav-btn icon-bg" @click="handleMore">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/></svg>
        </view>
      </view>

      <view class="nav-slot center">
        <view class="scenario-pill" @click="selectScenario">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>
          <text class="scenario-text">选择情景</text>
        </view>
      </view>

      <view class="nav-slot right">
        <view class="subtitle-pill" :class="{ active: showSubtitle }" @click="toggleSubtitle">
          <text class="subtitle-text">字幕</text>
        </view>
      </view>
    </view>

    <!-- Center Sphere -->
    <view class="sphere-container">
      <view class="sphere-wrapper" @click="handleSphereClick">
        <view class="orbit orbit-1"></view>
        <view class="orbit orbit-2"></view>
        <view class="glow-sphere" :class="[chatStore.voiceCallStatus]">
          <view class="inner-blur"></view>
          <view class="waveform" v-if="chatStore.voiceCallStatus === 'speaking'">
            <view class="wave-bar" v-for="i in 18" :key="i"></view>
          </view>
        </view>
      </view>
    </view>

    <!-- Status & Transcript -->
    <view class="status-section">
      <view class="dots-loader" v-if="chatStore.voiceCallStatus === 'thinking' || chatStore.voiceCallStatus === 'speaking'">
        <view class="dot"></view>
        <view class="dot"></view>
        <view class="dot"></view>
      </view>
      <text class="status-msg">{{ displayMsg }}</text>
      <scroll-view class="transcript-box" v-if="showSubtitle && (chatStore.aiText || chatStore.transcript)" scroll-y :show-scrollbar="true">
        <text class="transcript-text">{{ chatStore.aiText || chatStore.transcript }}</text>
      </scroll-view>
    </view>

    <!-- Bottom Controls -->
    <view class="controls-footer safe-bottom">
      <view class="control-btn" :class="{ active: chatStore.isMuted }" @click="chatStore.setMuted(!chatStore.isMuted)">
        <image v-if="!chatStore.isMuted" src="/static/麦克风.png" class="control-icon" mode="aspectFit" />
        <image v-else src="/static/关闭扬声器.png" class="control-icon" mode="aspectFit" />
      </view>
      <view class="control-btn" @click="handleKeyboard">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="2" y="4" width="20" height="16" rx="2" ry="2"/>
          <line x1="6" y1="8" x2="6" y2="8"/><line x1="10" y1="8" x2="10" y2="8"/><line x1="14" y1="8" x2="14" y2="8"/><line x1="18" y1="8" x2="18" y2="8"/>
          <line x1="6" y1="12" x2="6" y2="12"/><line x1="10" y1="12" x2="10" y2="12"/><line x1="14" y1="12" x2="14" y2="12"/><line x1="18" y1="12" x2="18" y2="12"/>
          <line x1="7" y1="16" x2="17" y2="16"/>
        </svg>
      </view>
      <view class="control-btn" @click="handleVideo">
        <image src="/static/照相机.png" class="control-icon" mode="aspectFit" />
      </view>
      <view class="control-btn end-btn" @click="handleEnd">
        <image src="/static/挂断.png" class="control-icon" mode="aspectFit" />
      </view>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { chatStore } from '@/store/chatStore'
import { createVoiceWs } from '@/utils/ws'
import TrtcCloud from '@/TrtcCloud/lib/index'
import { TRTCAudioQuality, TRTCAudioRoute, TRTCAppScene } from '@/TrtcCloud/lib/TrtcDefines'
import permission from '@/TrtcCloud/permission'

const emit = defineEmits(['close'])

const muted = ref(false)
const showSubtitle = ref(true)
const wsRef = { current: null }
const audioQueue = []
const preloadQueue = []
let isPlaying = false
let innerAudio = null
let recorder = null
let shouldAutoRestartRecorder = true
let h5MediaStream = null
let h5MediaRecorder = null
let h5Chunks = []

const USE_TRTC = true

let trtcCloud = null
let trtcTaskId = null
let trtcUserId = ''
let trtcRoomId = ''

// 字幕累积相关变量
let currentRoundId = null
let accumulatedTranscript = ''
let trtcSessionId = ''

const TRTC_BOT_USER_ID = 'user_bot'
const TRTC_AUTO_INTERRUPT_VOLUME_THRESHOLD = 15
const TRTC_INTERRUPT_COOLDOWN_MS = 800
let trtcLastInterruptAt = 0

function sanitizeDisplayText(v, maxLen = 120) {
  if (v === null || v === undefined) return ''
  if (typeof v !== 'string') return ''
  let s = v.trim()
  if (!s) return ''
  // 防止把整段JSON打印到UI里
  if ((s.startsWith('{') && s.includes('"type"')) || (s.startsWith('[') && s.includes('"type"'))) return ''
  s = s.replace(/[\r\n\t]+/g, ' ').replace(/\s{2,}/g, ' ')
  if (s.length > maxLen) s = s.slice(0, maxLen) + '…'
  return s
}

async function ensureMicPermission() {
  // #ifdef APP-PLUS
  try {
    const sys = uni.getSystemInfoSync()
    if (sys?.platform === 'android') {
      const r = await permission.requestAndroidPermission('android.permission.RECORD_AUDIO')
      if (r === 1) return true
      if (r === -1) {
        uni.showModal({
          title: '需要麦克风权限',
          content: '请在系统设置中开启麦克风权限后再使用语音通话。',
          success: (res) => {
            if (res.confirm) {
              try {
                permission.gotoAppPermissionSetting()
              } catch (e) {}
            }
          }
        })
      }
      return false
    }
    // iOS: 这里无法弹系统授权框时，至少给用户指引
    const ok = permission.judgeIosPermission('record')
    if (!ok) {
      uni.showModal({
        title: '需要麦克风权限',
        content: '请在系统设置中开启麦克风权限后再使用语音通话。',
        success: (res) => {
          if (res.confirm) {
            try {
              permission.gotoAppPermissionSetting()
            } catch (e) {}
          }
        }
      })
    }
    return !!ok
  } catch (e) {
    return false
  }
  // #endif

  // #ifndef APP-PLUS
  return true
  // #endif
}

async function sendAudioBase64InChunks(base64, chunkChars = 16 * 1024) {
  if (!base64 || !wsRef.current) return
  const safeChunkChars = Math.max(1024, chunkChars - (chunkChars % 4))
  let offset = 0
  let seq = 0

  chatStore.setVoiceCallStatus('thinking')
  console.log('[audio] sending base64 len:', base64.length, 'chunkChars:', safeChunkChars)

  while (wsRef.current && offset < base64.length) {
    let end = Math.min(base64.length, offset + safeChunkChars)
    end = end - ((end - offset) % 4)
    if (end <= offset) end = Math.min(base64.length, offset + 4)

    const part = base64.slice(offset, end)
    offset = end
    seq += 1

    const ok = await wsRef.current.send({ type: 'audio', data: part, seq })
    if (!ok) {
      console.error('[audio] chunk send failed at seq:', seq)
      uni.showToast({ title: '音频发送失败，请重试', icon: 'none' })
      return
    }

    await new Promise((r) => setTimeout(r, 5))
  }

  if (!wsRef.current) return
  const okEnd = await wsRef.current.send({ type: 'speech_end' })
  if (!okEnd) {
    console.error('[audio] speech_end send failed')
    uni.showToast({ title: '发送结束失败，请重试', icon: 'none' })
  }
}

// --- VAD (自动语音端点检测) ---
let vadIsSpeaking = false
let vadHasSpeechInSegment = false
let vadLastSpeakAt = 0
let vadNoiseFloor = 0
let vadNoiseSamples = 0
let vadLastInterruptAt = 0
const VAD_SILENCE_MS = 800
const VAD_INTERRUPT_COOLDOWN_MS = 500

function u16ToBytesLE(v) {
  return [v & 0xff, (v >> 8) & 0xff]
}

function u32ToBytesLE(v) {
  return [v & 0xff, (v >> 8) & 0xff, (v >> 16) & 0xff, (v >> 24) & 0xff]
}

function buildWavBytes(pcmBytes, sampleRate) {
  const numChannels = 1
  const bitsPerSample = 16
  const byteRate = sampleRate * numChannels * (bitsPerSample / 8)
  const blockAlign = numChannels * (bitsPerSample / 8)
  const dataSize = pcmBytes.byteLength
  const buffer = new ArrayBuffer(44 + dataSize)
  const view = new Uint8Array(buffer)

  const writeStr = (offset, s) => {
    for (let i = 0; i < s.length; i++) view[offset + i] = s.charCodeAt(i)
  }

  let o = 0
  writeStr(o, 'RIFF')
  o += 4
  view.set(new Uint8Array(u32ToBytesLE(36 + dataSize)), o)
  o += 4
  writeStr(o, 'WAVE')
  o += 4
  writeStr(o, 'fmt ')
  o += 4
  view.set(new Uint8Array(u32ToBytesLE(16)), o)
  o += 4
  view.set(new Uint8Array(u16ToBytesLE(1)), o)
  o += 2
  view.set(new Uint8Array(u16ToBytesLE(numChannels)), o)
  o += 2
  view.set(new Uint8Array(u32ToBytesLE(sampleRate)), o)
  o += 4
  view.set(new Uint8Array(u32ToBytesLE(byteRate)), o)
  o += 4
  view.set(new Uint8Array(u16ToBytesLE(blockAlign)), o)
  o += 2
  view.set(new Uint8Array(u16ToBytesLE(bitsPerSample)), o)
  o += 2
  writeStr(o, 'data')
  o += 4
  view.set(new Uint8Array(u32ToBytesLE(dataSize)), o)
  o += 4
  view.set(new Uint8Array(pcmBytes), o)

  return buffer
}

function readFileBase64WithTimeout(fs, filePath, timeoutMs = 2000) {
  return new Promise((resolve, reject) => {
    let done = false
    const timer = setTimeout(() => {
      if (done) return
      done = true
      console.log('[readFile] timeout', filePath)
      reject(new Error('readFile timeout'))
    }, timeoutMs)

    console.log('[readFile] start', filePath)
    fs.readFile({
      filePath,
      encoding: 'base64',
      success: (r) => {
        if (done) return
        done = true
        clearTimeout(timer)
        console.log('[readFile] success len', r?.data?.length)
        resolve(r?.data)
      },
      fail: (e) => {
        if (done) return
        done = true
        clearTimeout(timer)
        console.log('[readFile] fail', e)
        reject(e)
      }
    })
  })
}

function readPcmArrayBufferWithFallback(filePath) {
  return new Promise(async (resolve, reject) => {
    try {
      console.log('[readPcm] start', filePath)
      if (typeof uni.getFileSystemManager === 'function') {
        const fs = uni.getFileSystemManager()
        for (let i = 0; i < 5; i++) {
          try {
            console.log('[readPcm] attempt', i + 1)
            const b64 = await readFileBase64WithTimeout(fs, filePath, 2000)
            if (b64) {
              const buf = uni.base64ToArrayBuffer(b64)
              console.log('[readPcm] uni success byteLength', buf?.byteLength)
              return resolve(buf)
            }
          } catch (e) {
            console.log('[readPcm] attempt', i + 1, 'error', e)
            if (i === 4) throw e
            await new Promise((r) => setTimeout(r, 80))
          }
        }
      }

      // #ifdef APP-PLUS
      if (typeof plus !== 'undefined' && plus.io?.resolveLocalFileSystemURL) {
        console.log('[readPcm] try plus.io', filePath)
        let plusPath = filePath
        if (filePath.startsWith('_doc')) {
          plusPath = plus.io.convertLocalFileSystemURL(filePath)
          console.log('[readPcm] plusPath converted', plusPath)
        }
        plus.io.resolveLocalFileSystemURL(
          plusPath,
          (entry) => {
            console.log('[readPcm] plus entry ok')
            entry.file(
              (file) => {
                console.log('[readPcm] plus file ok')
                const reader = new plus.io.FileReader()
                reader.onloadend = (evt) => {
                  try {
                    const dataUrl = evt?.target?.result
                    console.log('[readPcm] plus FileReader dataUrl len', dataUrl?.length)
                    if (!dataUrl) return reject(new Error('FileReader empty'))
                    const base64 = dataUrl.split(',')[1]
                    const buf = uni.base64ToArrayBuffer(base64)
                    console.log('[readPcm] plus converted byteLength', buf?.byteLength)
                    if (!buf) return reject(new Error('base64ToArrayBuffer failed'))
                    resolve(buf)
                  } catch (e) {
                    console.log('[readPcm] plus FileReader error', e)
                    reject(e)
                  }
                }
                reader.onerror = (e) => {
                  console.log('[readPcm] plus FileReader onerror', e)
                  reject(e)
                }
                reader.readAsDataURL(file)
              },
              (e) => {
                console.log('[readPcm] plus entry.file error', e)
                reject(e)
              }
            )
          },
          (e) => {
            console.log('[readPcm] plus resolveLocalFileSystemURL error', e)
            reject(e)
          }
        )
        return
      }
      // #endif

      console.log('[readPcm] no fallback available')
      reject(new Error('no file reader available'))
    } catch (e) {
      console.log('[readPcm] outer error', e)
      reject(e)
    }
  })
}

const displayMsg = computed(() => {
  if (chatStore.error) return chatStore.error
  const map = {
    listening: '你可以开始说话',
    thinking: '正在思考...',
    speaking: '正在说话...',
    idle: '连接中...',
    error: '连接失败'
  }
  return map[chatStore.voiceCallStatus] || '你可以开始说话'
})

// --- Recording Logic ---
async function checkPermission() {
  return new Promise((resolve) => {
    // #ifdef APP-PLUS
    plus.android.requestPermissions(['android.permission.RECORD_AUDIO'], (e) => {
      if (e.deniedAlways.length > 0 || e.deniedPresent.length > 0) {
        uni.showModal({
          title: '权限提示',
          content: '语音通话需要录音权限，请前往设置开启',
          showCancel: false
        })
        resolve(false)
      } else {
        resolve(true)
      }
    })
    // #endif
    // #ifndef APP-PLUS
    resolve(true)
    // #endif
  })
}

async function initRecorder() {
  const hasPermission = await checkPermission()
  if (!hasPermission) return

  if (typeof uni.getRecorderManager !== 'function') {
    if (typeof window === 'undefined' || !navigator?.mediaDevices?.getUserMedia) {
      uni.showModal({
        title: '提示',
        content: '当前环境不支持录音，请在 App 或小程序中测试语音通话功能。',
        showCancel: false
      })
      return
    }

    if (h5MediaRecorder) return

    try {
      h5MediaStream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const options = {}
      if (window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported('audio/webm;codecs=opus')) {
        options.mimeType = 'audio/webm;codecs=opus'
      } else if (window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported('audio/webm')) {
        options.mimeType = 'audio/webm'
      }
      h5MediaRecorder = new MediaRecorder(h5MediaStream, options)

      h5MediaRecorder.onstart = () => {
        vadIsSpeaking = false
        vadHasSpeechInSegment = false
        vadLastSpeakAt = Date.now()
        vadNoiseFloor = 0
        vadNoiseSamples = 0
        h5Chunks = []
      }

      h5MediaRecorder.ondataavailable = (e) => {
        if (e?.data && e.data.size > 0) h5Chunks.push(e.data)
      }

      const blobToBase64 = (blob) =>
        new Promise((resolve, reject) => {
          const reader = new FileReader()
          reader.onloadend = () => resolve(reader.result)
          reader.onerror = reject
          reader.readAsDataURL(blob)
        })

      h5MediaRecorder.onstop = async () => {
        try {
          if (chatStore.isMuted || chatStore.voiceCallStatus === 'error') return
          if (!wsRef.current) return
          if (!h5Chunks.length) return

          const blob = new Blob(h5Chunks, { type: h5Chunks[0]?.type || 'audio/webm' })
          const dataUrl = await blobToBase64(blob)
          const base64 = String(dataUrl || '').split(',')[1]
          if (base64 && wsRef.current) await sendAudioBase64InChunks(base64)
        } finally {
          h5Chunks = []
          if (shouldAutoRestartRecorder) {
            setTimeout(() => {
              if (!chatStore.isMuted && chatStore.voiceCallStatus !== 'error') {
                startRecording()
              }
            }, 120)
          }
        }
      }
    } catch (e) {
      console.error('H5 获取麦克风失败:', e)
      uni.showToast({ title: '无法获取麦克风权限', icon: 'none' })
    }
    return
  }

  recorder = uni.getRecorderManager()
  if (!recorder) return
  
  recorder.onStart(() => {
    console.log('开始录音')
    vadIsSpeaking = false
    vadHasSpeechInSegment = false
    vadLastSpeakAt = Date.now()
    vadNoiseFloor = 0
    vadNoiseSamples = 0
  })

  recorder.onFrameRecorded((res) => {
    if (chatStore.isMuted || chatStore.voiceCallStatus === 'error') return
    if (!res || !res.frameBuffer) return

    // frameBuffer 在 pcm 模式下为 Int16 PCM
    const pcm = new Int16Array(res.frameBuffer)
    if (!pcm.length) return

    let sum = 0
    for (let i = 0; i < pcm.length; i++) {
      const v = pcm[i] / 32768
      sum += v * v
    }
    const rms = Math.sqrt(sum / pcm.length)
    const now = Date.now()

    // 估计噪声底（前 2s 逐步收敛）
    if (vadNoiseSamples < 120) {
      vadNoiseFloor = (vadNoiseFloor * vadNoiseSamples + rms) / (vadNoiseSamples + 1)
      vadNoiseSamples += 1
    }

    const threshold = Math.max(0.015, vadNoiseFloor * 3.2)
    const isSpeech = rms > threshold

    // 说话开始：触发“自动打断”
    if (isSpeech) {
      vadLastSpeakAt = now
      vadHasSpeechInSegment = true
      if (!vadIsSpeaking) {
        vadIsSpeaking = true
        if ((chatStore.voiceCallStatus === 'speaking' || chatStore.voiceCallStatus === 'thinking') && now - vadLastInterruptAt > VAD_INTERRUPT_COOLDOWN_MS) {
          vadLastInterruptAt = now
          handleInterrupt()
        }
      }
      return
    }

    // 静音：若已说过话且静音达到阈值，结束本段
    if (vadHasSpeechInSegment && now - vadLastSpeakAt >= VAD_SILENCE_MS) {
      vadIsSpeaking = false
      // 结束当前录音段，onStop 中会发送 audio + speech_end
      stopRecording()
      chatStore.setVoiceCallStatus('thinking')
    }
  })
  
  recorder.onStop((res) => {
    console.log('录音停止', res.tempFilePath)
    console.log('[onStop] status:', chatStore.voiceCallStatus, 'muted:', chatStore.isMuted)
    if (chatStore.isMuted || chatStore.voiceCallStatus === 'error') {
      console.log('[onStop] ignored: muted or error')
      return
    }
    if (!res || !res.tempFilePath) {
      console.log('[onStop] ignored: missing tempFilePath', res)
      return
    }
    if (!wsRef.current) {
      console.log('[onStop] ignored: wsRef.current is null')
      return
    }
    console.log('[onStop] wsRef.current:', wsRef.current)

    console.log('[onStop] reading pcm...')
    readPcmArrayBufferWithFallback(res.tempFilePath)
      .then((pcmBuffer) => {
        try {
          if (!pcmBuffer || !pcmBuffer.byteLength) {
            console.error('PCM buffer empty')
            return
          }
          const wavBuffer = buildWavBytes(pcmBuffer, 16000)
          const base64 = uni.arrayBufferToBase64(wavBuffer)
          console.log('[audio] wav base64 len:', base64?.length || 0)
          if (base64 && wsRef.current) {
            void sendAudioBase64InChunks(base64)
          }
        } catch (e) {
          console.error('处理录音数据失败:', e)
        }
      })
      .catch((e) => {
        console.error('读取录音文件失败:', e)
      })
    
    if (shouldAutoRestartRecorder) {
      setTimeout(() => {
        if (!chatStore.isMuted && chatStore.voiceCallStatus !== 'error') {
          startRecording()
        }
      }, 120)
    }
  })
  
  recorder.onError((err) => {
    console.error('录音错误:', err)
    uni.showToast({ title: '录音失败，请检查权限', icon: 'none' })
  })
}

function startRecording() {
  if (recorder && typeof recorder.start === 'function') {
    recorder.start({
      duration: 600000, // 最长10分钟
      sampleRate: 16000,
      numberOfChannels: 1,
      encodeBitRate: 48000,
      format: 'pcm',
      frameSize: 4 // 每 4kb 触发一次分片
    })
    return
  }

  if (h5MediaRecorder && h5MediaRecorder.state !== 'recording') {
    h5MediaRecorder.start(250)
    return
  }

  initRecorder().then(() => {
    if (recorder && typeof recorder.start === 'function') {
      startRecording()
    } else if (h5MediaRecorder && h5MediaRecorder.state !== 'recording') {
      h5MediaRecorder.start(250)
    }
  })
}

function stopRecording() {
  if (recorder && typeof recorder.stop === 'function') recorder.stop()
  if (h5MediaRecorder && h5MediaRecorder.state === 'recording') h5MediaRecorder.stop()
}

// 点击球体手动结束说话 (触发生成)
function handleSphereClick() {
  uni.vibrateShort({
    success: () => console.log('vibrate success')
  })

  if (USE_TRTC) {
    // TRTC 模式下，语音采集由 TRTC 负责；点击球体仅用于打断 AI
    if (chatStore.voiceCallStatus === 'speaking' || chatStore.voiceCallStatus === 'thinking') {
      handleInterrupt()
    }
    return
  }
  
  if (chatStore.voiceCallStatus === 'listening') {
    // 结束当前录音段，onStop 中会发送 audio + speech_end
    stopRecording()
    chatStore.setVoiceCallStatus('thinking')
  } else if (chatStore.voiceCallStatus === 'speaking') {
    handleInterrupt()
  }
}

function toggleSubtitle() {
  showSubtitle.value = !showSubtitle.value
}

function handleMore() {
  uni.showActionSheet({
    itemList: ['静音模式', '通话设置', '关于心灯语音'],
    success: (res) => {
      if (res.tapIndex === 0) {
        chatStore.setMuted(!chatStore.isMuted)
        uni.showToast({ title: chatStore.isMuted ? '已静音' : '已取消静音', icon: 'none' })
      } else if (res.tapIndex === 1) {
        uni.showToast({ title: '通话设置开发中', icon: 'none' })
      } else if (res.tapIndex === 2) {
        uni.showModal({
          title: '关于心灯语音',
          content: '基于 GLM-4-Voice 的端到端全双工实时语音通话系统，提供低延迟、拟人化的交互体验。',
          showCancel: false
        })
      }
    }
  })
}

function selectScenario() {
  uni.showActionSheet({
    itemList: ['日常健康咨询', '急诊自救指导', '心理疏导建议', '中医调理方案'],
    success: (res) => {
      const scenarios = ['日常咨询', '急诊自救', '心理疏导', '中医调理']
      const scenario = scenarios[res.tapIndex]
      uni.showToast({ title: `已切换至: ${scenario}`, icon: 'none' })
      // 发送系统指令切换提示词
      wsRef.current?.send({ 
        type: 'system_instruction', 
        instruction: `switch_scenario:${scenario}` 
      })
    }
  })
}

function handleKeyboard() {
  // 切换到键盘输入，本质是结束通话回到聊天页
  handleEnd()
}

function handleVideo() {
  uni.showToast({ title: '视频通话功能开发中', icon: 'none' })
}

// --- WebSocket & Audio Logic (Kept from original) ---

function genId() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = (Math.random() * 16) | 0
    const v = c === 'x' ? r : (r & 0x3) | 0x8
    return v.toString(16)
  })
}

function getWsUrl() {
  const base = chatStore.wsBaseUrl || 'ws://localhost:8008'
  const sessionId = chatStore.currentSessionId || 'default'
  return `${base}/api/voice/ws/${sessionId}`
}

function ensurePlayer() {
  if (innerAudio) return
  // 使用 uni.createInnerAudioContext（App/H5 都可用），并以 MP3 为主
  console.log('[ensurePlayer] creating uni.createInnerAudioContext')
  innerAudio = uni.createInnerAudioContext()
  innerAudio.autoplay = false
  innerAudio.format = 'mp3'
  innerAudio.onCanplay(() => {
    console.log('[innerAudio] onCanplay')
    if (!isPlaying && preloadQueue.length > 0) {
      const nextPath = preloadQueue.shift()
      if (nextPath) {
        console.log('[innerAudio] onCanplay -> playing preloaded', nextPath)
        innerAudio.src = nextPath
        isPlaying = true
        innerAudio.play()
      }
    }
  })
  innerAudio.onPlay(() => {
    console.log('[innerAudio] onPlay')
  })
  innerAudio.onWaiting(() => {
    console.log('[innerAudio] onWaiting')
  })
  innerAudio.onEnded(() => {
    console.log('[innerAudio] onEnded')
    if (preloadQueue.length > 0) {
      const nextPath = preloadQueue.shift()
      if (nextPath) {
        console.log('[innerAudio] onEnded -> playing preloaded', nextPath)
        innerAudio.src = nextPath
        isPlaying = true
        innerAudio.play()
        preloadNext()
      }
    } else {
      isPlaying = false
      playNext()
    }
  })
  innerAudio.onStop(() => {
    console.log('[innerAudio] onStop')
    isPlaying = false
  })
  innerAudio.onError((e) => {
    console.error('[innerAudio] onError', e)
    isPlaying = false
    playNext()
  })
  console.log('[innerAudio] player ready')
}

function stopAllAudio() {
  audioQueue.length = 0
  preloadQueue.length = 0
  isPlaying = false
  if (innerAudio) {
    try {
      // #ifdef APP-PLUS
      innerAudio.stop()
      // #endif
      // #ifndef APP-PLUS
      innerAudio.stop()
      // #endif
    } catch (e) {}
  }
}

function enqueueAudio(base64) {
  if (!base64) {
    console.error('[enqueueAudio] empty base64')
    return
  }
  console.log('[enqueueAudio] base64 len', base64.length, 'queue before', audioQueue.length)
  audioQueue.push(base64)
  console.log('[enqueueAudio] BEFORE calling playNext')
  try {
    playNext()
    console.log('[enqueueAudio] AFTER calling playNext')
  } catch (e) {
    console.error('[enqueueAudio] playNext() threw error', e)
  }
}

function enqueueAudioUrl(url) {
  if (!url) {
    console.error('[enqueueAudioUrl] empty url')
    return
  }
  console.log('[enqueueAudioUrl] url', url, 'queue before', audioQueue.length)
  // #ifdef APP-PLUS
  // App 端：使用 plus.downloader 下载到 _doc（比 XHR/FileReader/写文件更稳定）
  const filename = `_doc/audio_${Date.now()}.mp3`
  console.log('[enqueueAudioUrl] downloading with plus.downloader to', filename)
  const task = plus.downloader.createDownload(
    url,
    { filename },
    (download, status) => {
      if (status === 200) {
        const localPath = plus.io.convertLocalFileSystemURL(download.filename)
        console.log('[enqueueAudioUrl] download success, localPath', localPath)
        audioQueue.push(localPath)
        preloadNext()
        playNext()
      } else {
        console.error('[enqueueAudioUrl] download failed, status', status)
        playNext()
      }
    }
  )
  task.start()
  // #endif
  // #ifndef APP-PLUS
  // H5 端：使用 uni.downloadFile
  const tempPath = `${uni.env?.USER_DATA_PATH || ''}/audio_${Date.now()}.mp3`
  console.log('[enqueueAudioUrl] downloading to', tempPath)
  uni.downloadFile({
    url: url,
    filePath: tempPath,
    success: (res) => {
      console.log('[enqueueAudioUrl] download success', res.tempFilePath || res.filePath)
      audioQueue.push(res.tempFilePath || res.filePath)
      preloadNext()
      playNext()
    },
    fail: (e) => {
      console.error('[enqueueAudioUrl] download fail', e)
      playNext()
    }
  })
  // #endif
}

function preloadNext() {
  const PRELOAD_TARGET = 3
  if (audioQueue.length === 0) return
  // 正在播放时尽量填满预加载缓冲；未播放时也允许提前缓冲 1 段
  const target = isPlaying ? PRELOAD_TARGET : 1
  while (preloadQueue.length < target && audioQueue.length > 0) {
    const nextPath = audioQueue.shift()
    if (nextPath && typeof nextPath === 'string') {
      preloadQueue.push(nextPath)
      console.log('[preloadNext] preloading', nextPath)
    }
  }
}

function playNext() {
  console.log('[playNext] ENTRY isPlaying', isPlaying, 'queue length', audioQueue.length)
  if (isPlaying) {
    console.log('[playNext] already playing')
    return
  }
  if (audioQueue.length === 0) {
    console.log('[playNext] queue empty')
    return
  }
  ensurePlayer()

  const item = audioQueue.shift()
  if (!item) {
    console.error('[playNext] item empty after shift')
    return
  }

  // 识别“可直接播放的音频源”：http(s)、file://、_doc、以及 Android 本地绝对路径
  const isPlayablePath =
    typeof item === 'string' &&
    (item.startsWith('http://') ||
      item.startsWith('https://') ||
      item.startsWith('file://') ||
      item.startsWith('_doc/') ||
      item.startsWith('/'))

  if (isPlayablePath) {
    console.log('[playNext] playing src', item)
    innerAudio.src = item
    console.log('[playNext] src set, calling play()')
    try {
      isPlaying = true
      innerAudio.play()
    } catch (e) {
      console.error('[playNext] play error', e)
      isPlaying = false
      playNext()
    }
    return
  }

  // 兜底：若队列里意外混入 base64，直接跳过，避免卡死
  console.warn('[playNext] unsupported item type, skipping')
  isPlaying = false
  playNext()
}

function fallbackToDataURL(base64) {
  console.log('[playNext] fallback to data URL')
  innerAudio.src = `data:audio/wav;base64,${base64}`
  try {
    isPlaying = true
    innerAudio.play()
  } catch (e) {
    console.error('[playNext] fallback play error', e)
    isPlaying = false
    playNext()
  }
}

function handleInterrupt() {
  if (USE_TRTC) {
    try {
      trtcCloud?.sendCustomCmdMsg({
        cmdID: 4,
        data: JSON.stringify({
          type: 20001,
          sender: trtcUserId,
          receiver: [TRTC_BOT_USER_ID],
          payload: { id: genId(), timestamp: Date.now() }
        }),
        reliable: true,
        ordered: true
      })
    } catch (e) {}
    chatStore.setVoiceCallStatus('listening')
    return
  }

  stopAllAudio()
  chatStore.resetVoiceBuffers()
  chatStore.setVoiceCallStatus('listening')
  const interrupt_id = genId()
  wsRef.current?.send({ type: 'interrupt', interrupt_id, generation_id: chatStore.activeGenerationId })
}

function handleEnd() {
  if (USE_TRTC) {
    void stopTrtcCall().finally(() => {
      chatStore.resetVoiceBuffers()
      chatStore.setVoiceCallStatus('idle')
      chatStore.setError(null)
      emit('close')
    })
    return
  }

  try {
    wsRef.current?.send({ type: 'end' })
  } catch (e) {}
  stopAllAudio()
  wsRef.current?.close()
  wsRef.current = null
  chatStore.resetVoiceBuffers()
  chatStore.setVoiceCallStatus('idle')
  chatStore.setError(null)
  emit('close')
}

function onWsMessage(msg) {
  if (!msg || !msg.type) return
  if (msg.type === 'ping') {
    wsRef.current?.send({ type: 'pong' })
    return
  }
  if (msg.type === 'interrupt_ack') {
    stopAllAudio() // 立即停止本地音频播放
    chatStore.setVoiceCallStatus('listening')
    // 如果最后一条是正在生成的 AI 消息，由于被打断了，我们可以加上 (已打断) 标识
    chatStore.updateLastAiMessage(chatStore.aiText + ' (已打断)')
    return
  }
  if (msg.type === 'generation_start' && msg.generation_id) {
    stopAllAudio() // 开启新生成时，确保之前的音频完全停止
    chatStore.setActiveGenerationId(msg.generation_id)
    chatStore.resetAiText()
    // 开启新一轮 AI 回复，在主聊天列表添加占位
    chatStore.addMessage(false, '...')
    return
  }
  if (msg.type === 'status') {
    if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId) return
    if (msg.status) chatStore.setVoiceCallStatus(msg.status)
    return
  }
  if (msg.type === 'transcript') {
    if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId) return
    
    // 累积同一轮对话的多个 Transcript 事件
    const roundId = msg.roundId || msg.round_id
    if (roundId !== currentRoundId) {
      // 新一轮对话,重置累积内容
      currentRoundId = roundId
      accumulatedTranscript = msg.text || ''
    } else {
      // 同一轮对话,追加内容
      if (msg.text) {
        accumulatedTranscript += msg.text
      }
    }
    
    chatStore.setTranscript(accumulatedTranscript)
    chatStore.resetAiText()
    // 实时同步语音识别出的用户文本到主聊天列表
    if (accumulatedTranscript && accumulatedTranscript !== '开始处理音频流...') {
       chatStore.updateLastUserMessage(accumulatedTranscript)
    }
    return
  }
  if (msg.type === 'text_delta') {
    if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId) return
    chatStore.appendAiText(msg.text)
    // 实时更新主聊天列表中的 AI 回复内容
    chatStore.updateLastAiMessage(chatStore.aiText)
    return
  }
  if (msg.type === 'audio_response') {
    console.log('[ws audio_response] seq', msg.seq, 'data len', msg.data?.length, 'url', msg.url, 'url_mp3', msg.url_mp3)
    if (Date.now() < (chatStore.ignoreAudioUntil || 0)) {
      console.log('[ws audio_response] ignored: ignoreAudioUntil')
      return
    }
    if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId) {
      console.log('[ws audio_response] ignored: generation_id mismatch')
      return
    }
    const seq = Number(msg.seq || 0)
    if (seq && seq <= (chatStore.lastAudioSeq || 0)) {
      console.log('[ws audio_response] ignored: seq too old', seq, chatStore.lastAudioSeq)
      return
    }
    if (seq) chatStore.updateLastAudioSeq(seq)
    // 优先使用后端生成的 MP3 URL（更易播放）；无 MP3 时再退回 WAV URL
    const urlToPlay = msg.url_mp3 || msg.url
    if (urlToPlay) {
      enqueueAudioUrl(urlToPlay)
    } else if (msg.data) {
      // 兜底：仍保留 base64 入队，但不建议走到这里
      enqueueAudio(msg.data)
    }

    // audio_response 仅负责音频；文字以 text_delta 为准，避免重复追加
    return
  }
}

function httpPost(path, data) {
  const baseUrl = chatStore.apiBaseUrl
  return new Promise((resolve, reject) => {
    uni.request({
      url: `${baseUrl}${path}`,
      method: 'POST',
      data,
      success: (res) => {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(res.data)
        else reject(new Error(res?.data?.detail || `HTTP ${res.statusCode}`))
      },
      fail: (e) => reject(e)
    })
  })
}

async function startTrtcCall() {
  chatStore.resetVoiceBuffers()
  chatStore.setVoiceCallStatus('idle')
  chatStore.setError(null)

  trtcUserId = `${chatStore.userId || 'guest'}_${String(Date.now()).slice(-6)}`
  trtcRoomId = `room_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`
  trtcSessionId = genId()

  const micOk = await ensureMicPermission()
  if (!micOk) {
    chatStore.setError('麦克风权限未授予')
    chatStore.setVoiceCallStatus('error')
    return
  }

  let sigResp
  try {
    sigResp = await httpPost('/api/trtc/usersig', { user_id: trtcUserId, expire: 3600 })
  } catch (e) {
    chatStore.setError(`usersig 获取失败：${e?.message || e}`)
    chatStore.setVoiceCallStatus('error')
    return
  }

  try {
    trtcCloud = TrtcCloud.createInstance()
  } catch (e) {
    chatStore.setError(`TRTC 初始化失败：${e?.message || e}`)
    chatStore.setVoiceCallStatus('error')
    return
  }

  trtcCloud.off('*')

  trtcCloud.on('onError', (res) => {
    const code = res?.code ?? res
    const message = res?.message ?? ''
    chatStore.setError(`TRTC错误：${code} ${message}`)
    chatStore.setVoiceCallStatus('error')
  })

  trtcCloud.on('onEnterRoom', async (result) => {
    if (result <= 0) {
      chatStore.setError(`TRTC进房失败：${result}`)
      chatStore.setVoiceCallStatus('error')
      return
    }

    try {
      // 开启音量回调（用于“智能打断/抢话”）必须在 startLocalAudio 之前调用
      trtcCloud.enableAudioVolumeEvaluation(300)
      trtcCloud.setAudioRoute(TRTCAudioRoute.TRTCAudioRouteSpeaker)
      trtcCloud.startLocalAudio(TRTCAudioQuality.TRTCAudioQualitySpeech)
    } catch (e) {}

    chatStore.setVoiceCallStatus('listening')

    try {
      const startResp = await httpPost('/api/trtc/ai/start', {
        room_id: String(trtcRoomId),
        room_id_type: 1,
        target_user_id: trtcUserId,
        session_id: trtcSessionId,
        bot_user_id: 'user_bot',
        stt_language: 'zh',
        turn_detection_mode: 3,
        tts_config: {
          TTSType: 'flow',
          VoiceId: 'v-female-R2s4N9qJ',
          Model: 'flow_01_turbo',
          Speed: 1.0,
          Volume: 1.0,
          Pitch: 0,
          Language: 'zh'
        }
      })
      trtcTaskId = startResp?.task_id || null
    } catch (e) {
      chatStore.setError(`AI任务启动失败：${e?.message || e}`)
      chatStore.setVoiceCallStatus('error')
    }
  })

  trtcCloud.on('onExitRoom', () => {
    chatStore.setVoiceCallStatus('idle')
  })

  trtcCloud.on('onUserVoiceVolume', (res) => {
    if (!USE_TRTC) return
    const now = Date.now()
    if (now - trtcLastInterruptAt < TRTC_INTERRUPT_COOLDOWN_MS) return
    if (chatStore.voiceCallStatus !== 'speaking' && chatStore.voiceCallStatus !== 'thinking') return

    const userVolumes = res?.userVolumes
    if (!Array.isArray(userVolumes)) return

    let localVol = 0
    for (const it of userVolumes) {
      const uid = it?.userId
      const vol = Number(it?.volume ?? 0)
      if (!uid) localVol = Math.max(localVol, vol)
    }
    if (localVol >= TRTC_AUTO_INTERRUPT_VOLUME_THRESHOLD) {
      trtcLastInterruptAt = now
      handleInterrupt()
    }
  })

  trtcCloud.on('onRecvCustomCmdMsg', (payload) => {
    const cmdID = payload?.cmdID
    const message = payload?.message

    let parsed = null
    try {
      parsed = typeof message === 'string' ? JSON.parse(message) : null
    } catch (e) {
      parsed = null
    }

    let type = parsed?.type
    if (!type) {
      if (cmdID === 1) type = 10000
      else if (cmdID === 2) type = 10001
      else if (cmdID === 3) type = 20000
      else if (cmdID === 4) type = 20001
      else type = cmdID
    }

    const p = parsed?.payload || {}
    const status = parsed?.status || p?.status
    const state = p?.state

    if (type === 10000) {
      const t = sanitizeDisplayText(p?.text || parsed?.text)
      if (t) {
        chatStore.setTranscript(t)
        chatStore.updateLastUserMessage(t)
      }
      return
    }

    // 会话已就绪
    if (type === 10003) {
      if (status === 'session_ready') {
        chatStore.setVoiceCallStatus('listening')
      }
      return
    }

    if (type === 20000) {
      const delta = sanitizeDisplayText(p?.delta || p?.text || parsed?.text || parsed?.data, 240)
      if (delta) {
        chatStore.appendAiText(delta)
        chatStore.updateLastAiMessage(chatStore.aiText)
      }
      return
    }

    if (type === 10001) {
      // TRTC AI 对话通过 payload.state 下发状态机：这里做一个稳健映射
      // 经验映射：1=聆听(可说话)，2=思考，3=说话
      if (typeof state === 'number') {
        if (state === 1) chatStore.setVoiceCallStatus('listening')
        else if (state === 2) chatStore.setVoiceCallStatus('thinking')
        else if (state === 3) chatStore.setVoiceCallStatus('speaking')
        else chatStore.setVoiceCallStatus('listening')
      } else if (status) {
        // 兼容自定义 status 文本（若后端/机器人按旧协议发送）
        const s = String(status)
        if (s === 'listening' || s === 'thinking' || s === 'speaking' || s === 'idle' || s === 'error') {
          chatStore.setVoiceCallStatus(s)
        }
      }
      return
    }

    if (type === 20001) {
      chatStore.setVoiceCallStatus('listening')
    }
  })

  try {
    trtcCloud.enterRoom(
      {
        sdkAppId: Number(sigResp?.sdk_app_id || sigResp?.sdkAppId || 0),
        userId: trtcUserId,
        userSig: sigResp?.user_sig || sigResp?.userSig,
        roomId: 0,
        strRoomId: trtcRoomId
      },
      TRTCAppScene.TRTCAppSceneAudioCall
    )
  } catch (e) {
    chatStore.setError(`TRTC enterRoom 失败：${e?.message || e}`)
    chatStore.setVoiceCallStatus('error')
  }
}

async function stopTrtcCall() {
  try {
    if (trtcTaskId) {
      await httpPost('/api/trtc/ai/stop', { task_id: trtcTaskId })
    }
  } catch (e) {}
  trtcTaskId = null

  try {
    trtcCloud?.stopLocalAudio()
  } catch (e) {}
  try {
    trtcCloud?.exitRoom()
  } catch (e) {}
  try {
    TrtcCloud.destroyInstance()
  } catch (e) {}
  trtcCloud = null
}

watch(
  () => chatStore.isMuted,
  (v) => {
    if (!USE_TRTC) return
    try {
      trtcCloud?.muteLocalAudio(!!v)
    } catch (e) {}
  }
)

onMounted(() => {
  if (USE_TRTC) {
    void startTrtcCall()
    return
  }
  chatStore.setVoiceCallStatus('listening')
  const wsUrl = getWsUrl()
  wsRef.current = createVoiceWs({
    url: wsUrl,
    onOpen: () => {
      chatStore.setError(null)
      wsRef.current?.send({ type: 'start' })
      chatStore.setVoiceCallStatus('listening')
      startRecording()
    },
    onMessage: onWsMessage,
    onClose: () => {
      chatStore.setVoiceCallStatus('idle')
      stopRecording()
    },
    onError: () => {
      chatStore.setError('无法连接到服务器')
      chatStore.setVoiceCallStatus('error')
      stopRecording()
    }
  })
})

onUnmounted(() => {
  if (USE_TRTC) {
    void stopTrtcCall()
  }
  shouldAutoRestartRecorder = false
  stopRecording()
  try {
    wsRef.current?.close()
  } catch (e) {}
  wsRef.current = null
  stopAllAudio()
  if (innerAudio) {
    try {
      // #ifdef APP-PLUS
      innerAudio.stop()
      innerAudio.close()
      // #endif
      // #ifndef APP-PLUS
      innerAudio.destroy()
      // #endif
    } catch (e) {}
    innerAudio = null
  }
})
</script>

<style scoped>
.voice-page {
  position: fixed;
  inset: 0;
  background: #000;
  /* 多重渐变叠加实现深邃感 */
  background-image: 
    radial-gradient(circle at 50% 40%, rgba(44, 62, 80, 0.8) 0%, transparent 100%),
    radial-gradient(circle at 10% 20%, rgba(96, 165, 250, 0.15) 0%, transparent 40%),
    radial-gradient(circle at 90% 80%, rgba(45, 212, 191, 0.1) 0%, transparent 40%);
  display: flex;
  flex-direction: column;
  padding: 0 20px;
  padding-bottom: calc(140px + env(safe-area-inset-bottom));
  z-index: 10000;
  animation: slideUpFade 0.4s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  overflow: hidden;
}

@keyframes slideUpFade {
  from { opacity: 0; transform: translateY(100%) scale(0.9); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

/* Nav Header */
.nav-header {
  height: auto;
  padding-top: calc(var(--status-bar-height) + 18px);
  padding-bottom: 12px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  padding-left: 16px;
  padding-right: 16px;
  z-index: 200;
  position: relative;
  flex-shrink: 0;
  pointer-events: none; /* 让 Header 容器不拦截，仅子按钮拦截 */
}

.nav-btn, .nav-slot, .scenario-pill, .subtitle-pill {
  pointer-events: auto; /* 显式开启子项点击 */
}

.nav-slot {
  width: 33.3333%;
  display: flex;
  align-items: center;
}

.nav-slot.left {
  justify-content: flex-start;
}

.nav-slot.center {
  justify-content: center;
}

.nav-slot.right {
  justify-content: flex-end;
}

.nav-btn {
  width: 40px;
  height: 40px;
  border-radius: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(255, 255, 255, 0.1);
  transition: all 0.2s;
  pointer-events: auto;
}

.nav-btn:active {
  transform: scale(0.9);
  background: rgba(255, 255, 255, 0.2);
}

.scenario-pill {
  background: rgba(255, 255, 255, 0.1);
  padding: 6px 14px;
  border-radius: 20px;
  display: flex;
  flex-direction: row;
  align-items: center;
  gap: 6px;
  transition: all 0.2s;
  pointer-events: auto;
}

.scenario-pill:active {
  transform: scale(0.95);
  background: rgba(255, 255, 255, 0.2);
}

.scenario-text {
  font-size: 14px;
  color: #fff;
  font-weight: 500;
}

.subtitle-pill {
  background: rgba(255, 255, 255, 0.1);
  padding: 6px 16px;
  border-radius: 20px;
  transition: all 0.2s;
  pointer-events: auto;
}

.subtitle-pill:active {
  transform: scale(0.95);
}

.subtitle-pill.active {
  background: rgba(255, 255, 255, 0.3);
}

.subtitle-text {
  font-size: 14px;
  color: #fff;
}

/* Sphere Area */
.sphere-container {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  width: 100%;
  z-index: 10; /* 提升层级但低于页头页脚 */
}

.sphere-wrapper {
  width: 260px;
  height: 260px;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative; /* 移除 absolute 居中，依靠 flex 父容器 */
  pointer-events: auto;
}

.glow-sphere {
  width: 150px;
  height: 150px;
  border-radius: 50%;
  background: linear-gradient(135deg, #60a5fa 0%, #2dd4bf 100%);
  /* 增加多层级光晕效果 */
  box-shadow: 
    0 0 60px rgba(96, 165, 250, 0.6),
    0 0 120px rgba(96, 165, 250, 0.3),
    inset 0 0 40px rgba(255, 255, 255, 0.2);
  position: relative;
  z-index: 5;
  transition: all 0.8s cubic-bezier(0.34, 1.56, 0.64, 1);
  animation: calm-pulse 4s infinite ease-in-out;
  pointer-events: none;
  overflow: hidden;
  backdrop-filter: blur(5px);
}

.inner-blur {
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 30% 30%, rgba(255, 255, 255, 0.4) 0%, transparent 70%);
  filter: blur(10px);
}

.orbit {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 1px solid rgba(255, 255, 255, 0.15);
  pointer-events: none;
  z-index: 2;
}

.orbit-1 {
  width: 220px;
  height: 220px;
  animation: rotate-center 12s linear infinite;
}

.orbit-2 {
  width: 260px;
  height: 260px;
  animation: rotate-center-reverse 18s linear infinite;
  border-style: dashed;
}

@keyframes rotate-center {
  from { transform: translate(-50%, -50%) rotate(0deg); }
  to { transform: translate(-50%, -50%) rotate(360deg); }
}

@keyframes rotate-center-reverse {
  from { transform: translate(-50%, -50%) rotate(360deg); }
  to { transform: translate(-50%, -50%) rotate(0deg); }
}

@keyframes calm-pulse {
  0%, 100% { transform: scale(1); opacity: 0.9; }
  50% { transform: scale(1.05); opacity: 1; }
}

.glow-sphere.listening {
  background: transparent;
  box-shadow:
    0 0 40px rgba(96, 165, 250, 0.8),
    0 0 90px rgba(96, 165, 250, 0.45);
  border: 12px solid rgba(96, 165, 250, 0.9);
  animation: listening-pulse 2s infinite ease-in-out;
}

.glow-sphere.listening .inner-blur {
  display: none;
}

@keyframes listening-pulse {
  0%, 100% { transform: scale(1); box-shadow: 0 0 60px rgba(96, 165, 250, 0.5); }
  50% { transform: scale(1.1); box-shadow: 0 0 90px rgba(96, 165, 250, 0.8); }
}

.glow-sphere.thinking {
  animation: thinking-rotate 2s infinite linear;
  box-shadow: 0 0 100px rgba(45, 212, 191, 0.8);
}

@keyframes thinking-rotate {
  0% { transform: rotate(0deg) scale(0.95); }
  100% { transform: rotate(360deg) scale(0.95); }
}

.glow-sphere.speaking {
  background: rgba(0, 0, 0, 0.18);
  box-shadow:
    0 0 55px rgba(34, 197, 94, 0.65),
    0 0 110px rgba(250, 204, 21, 0.22);
  animation: speaking-pulse 0.8s infinite ease-in-out;
}

.glow-sphere.speaking .inner-blur {
  display: none;
}

.waveform {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 0 18px;
  z-index: 6;
}

.wave-bar {
  width: 6px;
  height: 34px;
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(96, 165, 250, 0.95) 0%, rgba(34, 197, 94, 0.95) 55%, rgba(250, 204, 21, 0.95) 100%);
  transform-origin: center bottom;
  animation: wave-scale 0.9s ease-in-out infinite;
}

.wave-bar:nth-child(3n) {
  height: 56px;
  animation-duration: 0.75s;
}

.wave-bar:nth-child(4n) {
  height: 44px;
  animation-duration: 0.85s;
}

.wave-bar:nth-child(5n) {
  height: 28px;
  animation-duration: 1s;
}

.wave-bar:nth-child(2n) {
  animation-delay: -0.25s;
}

.wave-bar:nth-child(7n) {
  animation-delay: -0.4s;
}

@keyframes wave-scale {
  0%, 100% { transform: scaleY(0.35); opacity: 0.75; }
  50% { transform: scaleY(1); opacity: 1; }
}

@keyframes speaking-pulse {
  0%, 100% { transform: scale(1.1); }
  50% { transform: scale(1.25); }
}

/* Status Section */
.status-section {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 60px;
  z-index: 100;
  position: relative;
  flex-shrink: 0;
}

.dots-loader {
  display: flex;
  flex-direction: row;
  gap: 8px;
  margin-bottom: 16px;
}

.dot {
  width: 8px;
  height: 8px;
  border-radius: 4px;
  background: #fff;
  opacity: 0.6;
  animation: bounce 1.4s infinite ease-in-out both;
}

.dot:nth-child(1) { animation-delay: -0.32s; }
.dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); opacity: 0.3; }
  40% { transform: scale(1); opacity: 1; }
}

.status-msg {
  font-size: 18px;
  color: rgba(255, 255, 255, 0.9);
  font-weight: 500;
}

.transcript-box {
  margin-top: 24px;
  max-width: 85%;
  height: 64px;
  min-height: 64px;
  max-height: 64px;
  text-align: center;
  background: rgba(255, 255, 255, 0.08);
  padding: 10px 18px;
  border-radius: 20px;
  backdrop-filter: blur(15px);
  border: 1px solid rgba(255, 255, 255, 0.1);
}

.transcript-text {
  font-size: 14px;
  color: #fff;
  line-height: 1.5;
  display: block;
  word-break: break-all;
}

/* Controls */
.controls-footer {
  height: 140px;
  display: flex;
  flex-direction: row;
  align-items: center;
  justify-content: space-around;
  padding-bottom: env(safe-area-inset-bottom);
  padding-left: 20px;
  padding-right: 20px;
  z-index: 200;
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  flex-shrink: 0;
  pointer-events: auto;
  background: linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.45) 35%, rgba(0,0,0,0.85) 100%);
  backdrop-filter: blur(10px);
}

.control-btn {
  width: 64px;
  height: 64px;
  border-radius: 32px;
  background: rgba(255, 255, 255, 0.12);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  pointer-events: auto;
}

.control-btn:active {
  transform: scale(0.85);
  background: rgba(255, 255, 255, 0.25);
}

.control-btn.active {
  background: rgba(255, 77, 79, 0.25);
  box-shadow: 0 0 15px rgba(255, 77, 79, 0.3);
}

.control-icon {
  width: 32px;
  height: 32px;
}

.end-btn {
  background: rgba(255, 77, 79, 0.15);
  border: 1px solid rgba(255, 77, 79, 0.2);
}

.end-btn:active {
  background: rgba(255, 77, 79, 0.3);
}

.safe-bottom {
  padding-bottom: constant(safe-area-inset-bottom);
  padding-bottom: env(safe-area-inset-bottom);
}
</style>
