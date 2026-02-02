if (typeof Promise !== "undefined" && !Promise.prototype.finally) {
  Promise.prototype.finally = function(callback) {
    const promise = this.constructor;
    return this.then(
      (value) => promise.resolve(callback()).then(() => value),
      (reason) => promise.resolve(callback()).then(() => {
        throw reason;
      })
    );
  };
}
;
if (typeof uni !== "undefined" && uni && uni.requireGlobal) {
  const global = uni.requireGlobal();
  ArrayBuffer = global.ArrayBuffer;
  Int8Array = global.Int8Array;
  Uint8Array = global.Uint8Array;
  Uint8ClampedArray = global.Uint8ClampedArray;
  Int16Array = global.Int16Array;
  Uint16Array = global.Uint16Array;
  Int32Array = global.Int32Array;
  Uint32Array = global.Uint32Array;
  Float32Array = global.Float32Array;
  Float64Array = global.Float64Array;
  BigInt64Array = global.BigInt64Array;
  BigUint64Array = global.BigUint64Array;
}
;
if (uni.restoreGlobal) {
  uni.restoreGlobal(Vue, weex, plus, setTimeout, clearTimeout, setInterval, clearInterval);
}
(function(vue) {
  "use strict";
  function requireNativePlugin(name) {
    return weex.requireModule(name);
  }
  function formatAppLog(type, filename, ...args) {
    if (uni.__log__) {
      uni.__log__(type, filename, ...args);
    } else {
      console[type].apply(console, [...args, filename]);
    }
  }
  const chatStore = vue.reactive({
    userId: "guest",
    currentSessionId: "default",
    sessions: [],
    apiBaseUrl: "http://10.51.129.26:8001",
    wsBaseUrl: "ws://10.51.129.26:8001",
    isVoiceCallActive: false,
    voiceCallStatus: "idle",
    activeGenerationId: null,
    lastAudioSeq: 0,
    ignoreAudioUntil: 0,
    transcript: "",
    aiText: "",
    error: null,
    isGenerating: false,
    isReasoning: false,
    isDrawing: false,
    isMuted: false,
    riskLevel: "none",
    crisisDetected: false,
    currentRequestTask: null,
    quickReplies: [],
    messages: [
      { isUser: false, content: "你好！我是你的 AI 医疗健康助手。我可以为你提供健康咨询、疾病预警和生活建议。请问有什么可以帮你的吗？" }
    ],
    setRisk(level, detected) {
      this.riskLevel = level || "none";
      this.crisisDetected = !!detected;
    },
    resetRisk() {
      this.riskLevel = "none";
      this.crisisDetected = false;
    },
    setReasoning(v) {
      this.isReasoning = v;
      if (v)
        this.isDrawing = false;
    },
    setDrawing(v) {
      this.isDrawing = v;
      if (v)
        this.isReasoning = false;
    },
    setMuted(v) {
      this.isMuted = v;
    },
    setVoiceCallActive(v) {
      this.isVoiceCallActive = v;
    },
    setVoiceCallStatus(v) {
      this.voiceCallStatus = v;
      if (v === "thinking" || v === "speaking") {
        this.isGenerating = true;
      } else if (v === "listening" || v === "idle") {
        this.isGenerating = false;
      }
    },
    setActiveGenerationId(id) {
      this.activeGenerationId = id;
      this.lastAudioSeq = 0;
    },
    setIgnoreAudioUntil(ts) {
      this.ignoreAudioUntil = ts;
    },
    updateLastAudioSeq(seq) {
      this.lastAudioSeq = Math.max(this.lastAudioSeq || 0, seq || 0);
    },
    appendAiText(delta) {
      this.aiText += delta || "";
    },
    resetAiText() {
      this.aiText = "";
    },
    resetVoiceBuffers() {
      this.activeGenerationId = null;
      this.lastAudioSeq = 0;
      this.ignoreAudioUntil = Date.now() + 500;
      this.isGenerating = false;
    },
    setTranscript(t) {
      this.transcript = t || "";
    },
    setError(e) {
      this.error = e;
      this.isGenerating = false;
    },
    addMessage(isUser, content) {
      if (this.messages.length > 0) {
        const last = this.messages[this.messages.length - 1];
        if (last.isUser === isUser && last.content === content && content !== "...")
          return;
      }
      this.messages.push({ isUser, content });
    },
    updateLastUserMessage(content) {
      if (this.messages.length > 0 && this.messages[this.messages.length - 1].isUser) {
        this.messages[this.messages.length - 1].content = content;
      } else {
        this.addMessage(true, content);
      }
    },
    updateLastAiMessage(content) {
      if (this.messages.length > 0 && !this.messages[this.messages.length - 1].isUser) {
        this.messages[this.messages.length - 1].content = content;
      } else {
        this.addMessage(false, content);
      }
    },
    stopGeneration() {
      if (this.currentRequestTask) {
        this.currentRequestTask.abort();
        this.currentRequestTask = null;
      }
      this.isGenerating = false;
      if (this.messages.length > 0) {
        const lastMsg = this.messages[this.messages.length - 1];
        if (!lastMsg.isUser && (lastMsg.content === "" || lastMsg.content === "...")) {
          lastMsg.content = "（已中止）";
        }
      }
    },
    async fetchSessions() {
      try {
        const baseUrl = this.apiBaseUrl;
        uni.request({
          url: `${baseUrl}/api/chat/sessions?user_id=${this.userId}`,
          method: "GET",
          success: (res) => {
            if (res.statusCode === 200) {
              this.sessions = res.data;
            }
          }
        });
      } catch (e) {
        formatAppLog("error", "at store/chatStore.js:136", "获取会话列表失败", e);
      }
    },
    switchSession(sessionId) {
      this.currentSessionId = sessionId;
      this.messages = [
        { isUser: false, content: "正在加载会话内容..." }
      ];
      this.loadHistory(sessionId);
    },
    async deleteSession(sessionId) {
      try {
        const baseUrl = this.apiBaseUrl;
        uni.request({
          url: `${baseUrl}/api/chat/sessions/${sessionId}`,
          method: "DELETE",
          success: (res) => {
            if (res.statusCode === 200) {
              this.fetchSessions();
              if (this.currentSessionId === sessionId) {
                this.currentSessionId = "default";
                this.messages = [{ isUser: false, content: "会话已删除，已为您切回默认会话。" }];
              }
            }
          }
        });
      } catch (e) {
        formatAppLog("error", "at store/chatStore.js:164", "删除会话失败", e);
      }
    },
    async loadHistory(sessionId) {
      try {
        const baseUrl = this.apiBaseUrl;
        uni.request({
          url: `${baseUrl}/api/chat/sessions/${sessionId}`,
          method: "GET",
          success: (res) => {
            if (res.statusCode === 200) {
              this.messages = res.data.messages.map((m) => ({
                isUser: m.role === "user",
                content: m.content
              }));
              if (this.messages.length === 0) {
                this.messages.push({ isUser: false, content: "你好！这里是新会话。" });
              }
            }
          }
        });
      } catch (e) {
        formatAppLog("error", "at store/chatStore.js:186", "加载历史失败", e);
      }
    }
  });
  function createVoiceWs({ url, onMessage, onOpen, onClose, onError }) {
    let socketTask = null;
    let isClosing = false;
    let reconnectCount = 0;
    const maxReconnectAttempts = 3;
    function connect() {
      if (isClosing)
        return;
      socketTask = uni.connectSocket({
        url,
        success() {
          formatAppLog("log", "at utils/ws.js:13", "WebSocket connect success");
        },
        fail(err) {
          formatAppLog("error", "at utils/ws.js:16", "WebSocket connect fail:", err);
          if (reconnectCount < maxReconnectAttempts) {
            reconnectCount++;
            setTimeout(connect, 2e3);
          } else {
            onError == null ? void 0 : onError(err);
          }
        }
      });
      socketTask.onOpen(() => {
        formatAppLog("log", "at utils/ws.js:27", "WebSocket opened");
        reconnectCount = 0;
        onOpen == null ? void 0 : onOpen();
      });
      socketTask.onClose((e) => {
        formatAppLog("log", "at utils/ws.js:33", "WebSocket closed:", e);
        if (!isClosing && reconnectCount < maxReconnectAttempts) {
          reconnectCount++;
          setTimeout(connect, 2e3);
        } else {
          onClose == null ? void 0 : onClose(e);
        }
      });
      socketTask.onError((e) => {
        formatAppLog("error", "at utils/ws.js:43", "WebSocket error:", e);
        if (!isClosing && reconnectCount < maxReconnectAttempts) {
          reconnectCount++;
          setTimeout(connect, 2e3);
        } else {
          onError == null ? void 0 : onError(e);
        }
      });
      socketTask.onMessage((res) => {
        try {
          const data = JSON.parse(res.data);
          onMessage == null ? void 0 : onMessage(data);
        } catch (e) {
        }
      });
    }
    connect();
    return {
      send(obj) {
        return new Promise((resolve) => {
          try {
            if (!socketTask)
              return resolve(false);
            socketTask.send({
              data: JSON.stringify(obj),
              success: () => resolve(true),
              fail: (err) => {
                formatAppLog("error", "at utils/ws.js:73", "WebSocket send fail:", err);
                resolve(false);
              }
            });
          } catch (e) {
            formatAppLog("error", "at utils/ws.js:78", "WebSocket send error:", e);
            resolve(false);
          }
        });
      },
      close() {
        isClosing = true;
        try {
          if (socketTask) {
            socketTask.close();
          }
        } catch (e) {
        }
      }
    };
  }
  const NAME = {
    ANDROID: "android",
    IOS: "ios",
    STRING: "string",
    FUNCTION: "function",
    BOOLEAN: "boolean",
    NUMBER: "number",
    LOG_PREFIX: "【UniApp-JS】"
  };
  const errorCodeUrl = "https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/ErrorCode.html";
  var TRTCVideoResolution;
  (function(TRTCVideoResolution2) {
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_120_120"] = 1] = "TRTCVideoResolution_120_120";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_160_160"] = 3] = "TRTCVideoResolution_160_160";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_270_270"] = 5] = "TRTCVideoResolution_270_270";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_480_480"] = 7] = "TRTCVideoResolution_480_480";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_160_120"] = 50] = "TRTCVideoResolution_160_120";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_240_180"] = 52] = "TRTCVideoResolution_240_180";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_280_210"] = 54] = "TRTCVideoResolution_280_210";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_320_240"] = 56] = "TRTCVideoResolution_320_240";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_400_300"] = 58] = "TRTCVideoResolution_400_300";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_480_360"] = 60] = "TRTCVideoResolution_480_360";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_640_480"] = 62] = "TRTCVideoResolution_640_480";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_960_720"] = 64] = "TRTCVideoResolution_960_720";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_160_90"] = 100] = "TRTCVideoResolution_160_90";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_256_144"] = 102] = "TRTCVideoResolution_256_144";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_320_180"] = 104] = "TRTCVideoResolution_320_180";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_480_270"] = 106] = "TRTCVideoResolution_480_270";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_640_360"] = 108] = "TRTCVideoResolution_640_360";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_960_540"] = 110] = "TRTCVideoResolution_960_540";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_1280_720"] = 112] = "TRTCVideoResolution_1280_720";
    TRTCVideoResolution2[TRTCVideoResolution2["TRTCVideoResolution_1920_1080"] = 114] = "TRTCVideoResolution_1920_1080";
  })(TRTCVideoResolution || (TRTCVideoResolution = {}));
  var TRTCVideoResolutionMode;
  (function(TRTCVideoResolutionMode2) {
    TRTCVideoResolutionMode2[TRTCVideoResolutionMode2["TRTCVideoResolutionModeLandscape"] = 0] = "TRTCVideoResolutionModeLandscape";
    TRTCVideoResolutionMode2[TRTCVideoResolutionMode2["TRTCVideoResolutionModePortrait"] = 1] = "TRTCVideoResolutionModePortrait";
  })(TRTCVideoResolutionMode || (TRTCVideoResolutionMode = {}));
  var TRTCVideoStreamType;
  (function(TRTCVideoStreamType2) {
    TRTCVideoStreamType2[TRTCVideoStreamType2["TRTCVideoStreamTypeBig"] = 0] = "TRTCVideoStreamTypeBig";
    TRTCVideoStreamType2[TRTCVideoStreamType2["TRTCVideoStreamTypeSmall"] = 1] = "TRTCVideoStreamTypeSmall";
    TRTCVideoStreamType2[TRTCVideoStreamType2["TRTCVideoStreamTypeSub"] = 2] = "TRTCVideoStreamTypeSub";
  })(TRTCVideoStreamType || (TRTCVideoStreamType = {}));
  var TRTCSnapshotSourceType;
  (function(TRTCSnapshotSourceType2) {
    TRTCSnapshotSourceType2[TRTCSnapshotSourceType2["TRTCSnapshotSourceTypeStream"] = 0] = "TRTCSnapshotSourceTypeStream";
    TRTCSnapshotSourceType2[TRTCSnapshotSourceType2["TRTCSnapshotSourceTypeView"] = 1] = "TRTCSnapshotSourceTypeView";
  })(TRTCSnapshotSourceType || (TRTCSnapshotSourceType = {}));
  var TRTCVideoFillMode;
  (function(TRTCVideoFillMode2) {
    TRTCVideoFillMode2[TRTCVideoFillMode2["TRTCVideoFillMode_Fill"] = 0] = "TRTCVideoFillMode_Fill";
    TRTCVideoFillMode2[TRTCVideoFillMode2["TRTCVideoFillMode_Fit"] = 1] = "TRTCVideoFillMode_Fit";
    TRTCVideoFillMode2[TRTCVideoFillMode2["TRTCVideoFillMode_ScaleFill"] = 2] = "TRTCVideoFillMode_ScaleFill";
  })(TRTCVideoFillMode || (TRTCVideoFillMode = {}));
  var TRTCVideoRotation;
  (function(TRTCVideoRotation2) {
    TRTCVideoRotation2[TRTCVideoRotation2["TRTCVideoRotation_0"] = 0] = "TRTCVideoRotation_0";
    TRTCVideoRotation2[TRTCVideoRotation2["TRTCVideoRotation_90"] = 1] = "TRTCVideoRotation_90";
    TRTCVideoRotation2[TRTCVideoRotation2["TRTCVideoRotation_180"] = 2] = "TRTCVideoRotation_180";
    TRTCVideoRotation2[TRTCVideoRotation2["TRTCVideoRotation_270"] = 3] = "TRTCVideoRotation_270";
  })(TRTCVideoRotation || (TRTCVideoRotation = {}));
  var TRTCVideoMirrorType;
  (function(TRTCVideoMirrorType2) {
    TRTCVideoMirrorType2[TRTCVideoMirrorType2["TRTCVideoMirrorType_Auto"] = 0] = "TRTCVideoMirrorType_Auto";
    TRTCVideoMirrorType2[TRTCVideoMirrorType2["TRTCVideoMirrorType_Enable"] = 1] = "TRTCVideoMirrorType_Enable";
    TRTCVideoMirrorType2[TRTCVideoMirrorType2["TRTCVideoMirrorType_Disable"] = 2] = "TRTCVideoMirrorType_Disable";
  })(TRTCVideoMirrorType || (TRTCVideoMirrorType = {}));
  var TRTCBeautyStyle;
  (function(TRTCBeautyStyle2) {
    TRTCBeautyStyle2[TRTCBeautyStyle2["TRTCBeautyStyleSmooth"] = 0] = "TRTCBeautyStyleSmooth";
    TRTCBeautyStyle2[TRTCBeautyStyle2["TRTCBeautyStyleNature"] = 1] = "TRTCBeautyStyleNature";
    TRTCBeautyStyle2[TRTCBeautyStyle2["TRTCBeautyStylePitu"] = 2] = "TRTCBeautyStylePitu";
  })(TRTCBeautyStyle || (TRTCBeautyStyle = {}));
  var TRTCAppScene;
  (function(TRTCAppScene2) {
    TRTCAppScene2[TRTCAppScene2["TRTCAppSceneVideoCall"] = 0] = "TRTCAppSceneVideoCall";
    TRTCAppScene2[TRTCAppScene2["TRTCAppSceneLIVE"] = 1] = "TRTCAppSceneLIVE";
    TRTCAppScene2[TRTCAppScene2["TRTCAppSceneAudioCall"] = 2] = "TRTCAppSceneAudioCall";
    TRTCAppScene2[TRTCAppScene2["TRTCAppSceneVoiceChatRoom"] = 3] = "TRTCAppSceneVoiceChatRoom";
  })(TRTCAppScene || (TRTCAppScene = {}));
  var TRTCRoleType;
  (function(TRTCRoleType2) {
    TRTCRoleType2[TRTCRoleType2["TRTCRoleAnchor"] = 20] = "TRTCRoleAnchor";
    TRTCRoleType2[TRTCRoleType2["TRTCRoleAudience"] = 21] = "TRTCRoleAudience";
  })(TRTCRoleType || (TRTCRoleType = {}));
  var TRTCAudioQuality;
  (function(TRTCAudioQuality2) {
    TRTCAudioQuality2[TRTCAudioQuality2["TRTCAudioQualitySpeech"] = 1] = "TRTCAudioQualitySpeech";
    TRTCAudioQuality2[TRTCAudioQuality2["TRTCAudioQualityDefault"] = 2] = "TRTCAudioQualityDefault";
    TRTCAudioQuality2[TRTCAudioQuality2["TRTCAudioQualityMusic"] = 3] = "TRTCAudioQualityMusic";
  })(TRTCAudioQuality || (TRTCAudioQuality = {}));
  var TRTCAudioRoute;
  (function(TRTCAudioRoute2) {
    TRTCAudioRoute2[TRTCAudioRoute2["TRTCAudioRouteSpeaker"] = 0] = "TRTCAudioRouteSpeaker";
    TRTCAudioRoute2[TRTCAudioRoute2["TRTCAudioRouteEarpiece"] = 1] = "TRTCAudioRouteEarpiece";
  })(TRTCAudioRoute || (TRTCAudioRoute = {}));
  var TRTCShareSource;
  (function(TRTCShareSource2) {
    TRTCShareSource2["InApp"] = "InApp";
    TRTCShareSource2["ByReplaykit"] = "ByReplaykit";
  })(TRTCShareSource || (TRTCShareSource = {}));
  var TRTCGSensorMode;
  (function(TRTCGSensorMode2) {
    TRTCGSensorMode2[TRTCGSensorMode2["TRTC_GSENSOR_MODE_DISABLE"] = 0] = "TRTC_GSENSOR_MODE_DISABLE";
    TRTCGSensorMode2[TRTCGSensorMode2["TRTC_GSENSOR_MODE_UIAUTOLAYOUT"] = 1] = "TRTC_GSENSOR_MODE_UIAUTOLAYOUT";
  })(TRTCGSensorMode || (TRTCGSensorMode = {}));
  var TXSystemVolumeType;
  (function(TXSystemVolumeType2) {
    TXSystemVolumeType2[TXSystemVolumeType2["TXSystemVolumeTypeAuto"] = 0] = "TXSystemVolumeTypeAuto";
    TXSystemVolumeType2[TXSystemVolumeType2["TXSystemVolumeTypeMedia"] = 1] = "TXSystemVolumeTypeMedia";
    TXSystemVolumeType2[TXSystemVolumeType2["TXSystemVolumeTypeVOIP"] = 2] = "TXSystemVolumeTypeVOIP";
  })(TXSystemVolumeType || (TXSystemVolumeType = {}));
  const TXLiteJSError = {
    /**
     * 未知错误
     * @default 0xFFFF
     * @memberof module:ErrorCode
     */
    UNKNOWN: 65535,
    /**
     * 无效参数
     *
     * @default 0x1000
     * @memberof module:ErrorCode
     */
    INVALID_PARAMETER: 4096,
    /**
     * 非法操作
     *
     * @default 0x1001
     * @memberof module:ErrorCode
     */
    INVALID_OPERATION: 4097
  };
  const getErrorName = function(code) {
    for (let key in TXLiteJSError) {
      if (TXLiteJSError[key] === code) {
        return key;
      }
    }
    return "UNKNOWN";
  };
  class TrtcError extends Error {
    constructor({ code = TXLiteJSError.UNKNOWN, message, extraInfo }) {
      if (extraInfo) {
        const tempError = {
          errCode: code,
          errMsg: message,
          extraInfo: Object.assign(Object.assign({}, extraInfo), { errCodeUrl: errorCodeUrl })
        };
        super(JSON.stringify(tempError));
      } else {
        super(message + ` <${getErrorName(code)} 0x${code.toString(16)}>. Refer to: ${errorCodeUrl}`);
      }
      this.errCode = code;
      this.errMsg = message;
      this.extraInfo = Object.assign(Object.assign({}, extraInfo), { errCodeUrl: errorCodeUrl });
    }
    /**
     * 获取错误码<br>
     * 详细错误码列表参见 {@link module:ErrorCode ErrorCode}
     * @memberof TrtcError
     */
    getCode() {
      return this.errCode;
    }
  }
  function generateError_(error, code = TXLiteJSError.UNKNOWN, extraInfo) {
    return new TrtcError({
      code: error.code || code,
      message: `${NAME.LOG_PREFIX}${error.message}`,
      extraInfo
    });
  }
  var __awaiter = function(thisArg, _arguments, P, generator) {
    function adopt(value) {
      return value instanceof P ? value : new P(function(resolve) {
        resolve(value);
      });
    }
    return new (P || (P = Promise))(function(resolve, reject) {
      function fulfilled(value) {
        try {
          step(generator.next(value));
        } catch (e) {
          reject(e);
        }
      }
      function rejected(value) {
        try {
          step(generator["throw"](value));
        } catch (e) {
          reject(e);
        }
      }
      function step(result) {
        result.done ? resolve(result.value) : adopt(result.value).then(fulfilled, rejected);
      }
      step((generator = generator.apply(thisArg, _arguments || [])).next());
    });
  };
  const TrtcNativeTrtcCloudModule = requireNativePlugin("TRTCCloudUniPlugin-TRTCCloudImpl");
  const TXAudioEffectManagerModule = requireNativePlugin("TRTCCloudUniPlugin-TRTCCloudImpl-TXAudioEffectManagerModule");
  const TrtcEvent = requireNativePlugin("globalEvent");
  let trtcCloud = null;
  class TrtcCloudImpl {
    constructor() {
      this.listenersMap_ = /* @__PURE__ */ new Map();
    }
    static _createInstance() {
      try {
        if (trtcCloud) {
          return trtcCloud;
        }
        TrtcNativeTrtcCloudModule.sharedInstance();
        trtcCloud = new TrtcCloudImpl();
        return trtcCloud;
      } catch (error) {
        throw generateError_(error);
      }
    }
    static _getInstance() {
      if (trtcCloud) {
        return trtcCloud;
      }
      throw new TrtcError({
        code: TXLiteJSError.INVALID_OPERATION,
        message: "get trtcCloud failed, please create trtcCloud first"
      });
    }
    static _destroyInstance() {
      try {
        trtcCloud = null;
        TrtcNativeTrtcCloudModule.destroySharedInstance();
      } catch (error) {
        throw new TrtcError({
          code: error.code || TXLiteJSError.UNKNOWN,
          message: error.message,
          name: error.name
        });
      }
    }
    // 截图保存
    // async saveImage_(base64Data) {
    //   return new Promise((resolve, reject) => {
    //     let bitmap = new plus.nativeObj.Bitmap();
    //     bitmap.loadBase64Data(base64Data, () => {
    //       const url = "_doc/" + new Date().getTime() + ".png";  // url为时间戳命名方式
    //       __f__('log','at TrtcCloud/lib/TrtcCloudImpl.js:62','saveHeadImgFile', url);
    //       bitmap.save(url, { overwrite: true }, (i) => {
    //         uni.saveImageToPhotosAlbum({
    //           filePath: url,
    //           success: function() {
    //             uni.showToast({
    //               title: '图片保存成功',
    //               icon: 'none'
    //             })
    //             bitmap.clear();
    //             resolve({ code: 0, message: '图片保存成功' });
    //           }
    //         });
    //       }, (e) => {
    //         uni.showToast({
    //           title: '图片保存失败, 请重新截图',
    //           icon: 'none'
    //         })
    //         bitmap.clear();
    //         resolve({ code: -1, message: '图片保存失败, 请重新截图' });
    //       });
    //     });
    //   });
    // }
    on(event, callback) {
      if (typeof event !== NAME.STRING || typeof callback !== NAME.FUNCTION) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the on method parameter types. event type is a ${typeof event}; callback type is a ${typeof callback}`
        });
      }
      const nativeListener = (res) => __awaiter(this, void 0, void 0, function* () {
        const { data = [] } = res;
        const code = data[0];
        const message = data[1];
        const extraInfo = data[2];
        switch (event) {
          case "onEnterRoom": {
            const result = code;
            callback(result);
            break;
          }
          case "onExitRoom": {
            const reason = code;
            callback(reason);
            break;
          }
          case "onFirstVideoFrame": {
            const userId = code;
            const streamType = data[1];
            const width = data[2];
            const height = data[3];
            callback({ userId, streamType, width, height });
            break;
          }
          case "onFirstAudioFrame": {
            const userId = code;
            callback(userId);
            break;
          }
          case "onMicDidReady": {
            callback();
            break;
          }
          case "onCameraDidReady": {
            callback();
            break;
          }
          case "onNetworkQuality": {
            const localQuality = data[0];
            const remoteQuality = data[1];
            callback({ localQuality, remoteQuality });
            break;
          }
          case "onRemoteUserEnterRoom": {
            const userId = code;
            callback(userId);
            break;
          }
          case "onRemoteUserLeaveRoom": {
            const userId = code;
            const reason = message;
            callback({ userId, reason });
            break;
          }
          case "onSendFirstLocalAudioFrame": {
            callback();
            break;
          }
          case "onSendFirstLocalVideoFrame": {
            const streamType = code;
            callback(streamType);
            break;
          }
          case "onStatistics": {
            const statics = data[0];
            callback(statics);
            break;
          }
          case "onUserAudioAvailable": {
            const userId = code;
            const available = message;
            callback({ userId, available });
            break;
          }
          case "onUserVideoAvailable": {
            const userId = code;
            const available = message;
            callback({ userId, available });
            break;
          }
          case "onUserVoiceVolume": {
            const userVolumes = data[0];
            const totalVolume = data[1];
            callback({ userVolumes, totalVolume });
            break;
          }
          case "onSwitchRole": {
            callback({ code, message });
            break;
          }
          case "onScreenCaptureStarted": {
            callback({ code, message });
            break;
          }
          case "onScreenCapturePaused": {
            callback({ code, message });
            break;
          }
          case "onScreenCaptureResumed": {
            callback({ code, message });
            break;
          }
          case "onScreenCaptureStopped": {
            callback({ code, message });
            break;
          }
          case "onUserSubStreamAvailable": {
            const userId = code;
            const available = message;
            callback({ userId, available });
            break;
          }
          case "onSnapshotComplete": {
            callback({ base64Data: code, message });
            break;
          }
          case "onUserVideoSizeChanged": {
            callback(data);
            break;
          }
          case "onStart": {
            callback({ id: code, errCode: message });
            break;
          }
          case "onPlayProgress": {
            callback({ id: code, curPtsMS: message, durationMS: extraInfo });
            break;
          }
          case "onComplete": {
            callback({ id: code, errCode: message });
            break;
          }
          case "onConnectOtherRoom": {
            callback({ userId: "", errCode: code, errMsg: message });
            break;
          }
          case "onDisconnectOtherRoom": {
            callback({ errCode: code, errMsg: message });
            break;
          }
          case "onError": {
            formatAppLog("error", "at TrtcCloud/lib/TrtcCloudImpl.js:238", `onError: ${code}, ${message}, ${extraInfo}`);
            callback(generateError_({ message }, code, extraInfo));
            break;
          }
          case "onRecvCustomCmdMsg": {
            const userId = code;
            const cmdID = data[1] || 0;
            const seq = data[2] || 0;
            const message2 = data[3] || "";
            formatAppLog("error", "at TrtcCloud/lib/TrtcCloudImpl.js:247", `onRecvCustomCmdMsg: ${userId}, ${cmdID}, ${seq}, ${message2}`);
            callback({ userId, cmdID, seq, message: message2 });
            break;
          }
          default: {
            callback({ code, message, extraInfo });
          }
        }
      });
      this.listenersMap_.set(event, nativeListener);
      TrtcEvent.addEventListener(event, nativeListener);
    }
    off(event) {
      if (typeof event !== NAME.STRING) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the off method parameter types. event type is a ${typeof event} not a ${NAME.STRING}`
        });
      }
      try {
        if (event === "*") {
          this.listenersMap_.forEach((value, key) => {
            TrtcEvent.removeEventListener(key, value);
          });
          this.listenersMap_.clear();
        } else {
          TrtcEvent.removeEventListener(event, this.listenersMap_.get(event));
          this.listenersMap_.delete(event);
        }
      } catch (error) {
        throw generateError_(error);
      }
    }
    enterRoom(params, scene) {
      if (scene !== TRTCAppScene.TRTCAppSceneVideoCall && scene !== TRTCAppScene.TRTCAppSceneLIVE && scene !== TRTCAppScene.TRTCAppSceneAudioCall && scene !== TRTCAppScene.TRTCAppSceneVoiceChatRoom) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the enterRoom method parameters. scene is not of TRTCAppScene`
        });
      }
      try {
        const enterRoomParams = Object.assign(Object.assign({}, params), { role: params.role || TRTCRoleType.TRTCRoleAnchor, appScene: scene });
        TrtcNativeTrtcCloudModule.enterRoom(enterRoomParams);
      } catch (error) {
        throw generateError_(error);
      }
    }
    exitRoom() {
      try {
        TrtcNativeTrtcCloudModule.exitRoom();
      } catch (error) {
        throw generateError_(error);
      }
    }
    connectOtherRoom(params) {
      try {
        TrtcNativeTrtcCloudModule.connectOtherRoom(params);
      } catch (error) {
        throw generateError_(error);
      }
    }
    disconnectOtherRoom() {
      try {
        TrtcNativeTrtcCloudModule.disconnectOtherRoom();
      } catch (error) {
        throw generateError_(error);
      }
    }
    switchRole(role) {
      if (role !== TRTCRoleType.TRTCRoleAnchor && role !== TRTCRoleType.TRTCRoleAudience) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the switchRole method parameter. role is not of TRTCRoleType`
        });
      }
      try {
        role && TrtcNativeTrtcCloudModule.switchRole(role);
      } catch (error) {
        throw generateError_(error);
      }
    }
    startLocalPreview(isFrontCamera = true, viewId) {
      if (typeof isFrontCamera !== NAME.BOOLEAN || !viewId || typeof viewId !== NAME.STRING) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the startLocalPreview method parameters`
        });
      }
      try {
        let param = { isFrontCamera: !!isFrontCamera };
        param = viewId ? Object.assign(Object.assign({}, param), { userId: viewId }) : param;
        TrtcNativeTrtcCloudModule.startLocalPreview(param);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setVideoEncoderParam(param) {
      try {
        TrtcNativeTrtcCloudModule.setVideoEncoderParam(param);
      } catch (error) {
        throw generateError_(error);
      }
    }
    stopLocalPreview() {
      try {
        TrtcNativeTrtcCloudModule.stopLocalPreview();
      } catch (error) {
        throw generateError_(error);
      }
    }
    switchCamera(isFrontCamera) {
      if (typeof isFrontCamera !== NAME.BOOLEAN) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the switchCamera method parameter`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.switchCamera(isFrontCamera);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setLocalRenderParams(params) {
      try {
        const { rotation = TRTCVideoRotation.TRTCVideoRotation_0, fillMode = TRTCVideoFillMode.TRTCVideoFillMode_Fill, mirrorType = TRTCVideoMirrorType.TRTCVideoMirrorType_Auto } = params;
        TrtcNativeTrtcCloudModule.setLocalRenderParams({
          rotation,
          fillMode,
          mirrorType
        });
      } catch (error) {
        throw generateError_(error);
      }
    }
    muteLocalVideo(streamType, mute) {
      if (streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub || typeof mute !== NAME.BOOLEAN) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the muteLocalVideo method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.muteLocalVideo({ streamType, mute: !!mute });
      } catch (error) {
        throw generateError_(error);
      }
    }
    startRemoteView(userId, streamType, viewId) {
      if (!userId || streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSmall && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub || !viewId) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the startRemoteView method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.startRemoteView({ userId, streamType, viewId });
      } catch (error) {
        throw generateError_(error);
      }
    }
    stopRemoteView(userId, streamType) {
      if (!userId || streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSmall && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the stopRemoteView method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.stopRemoteView({ userId, streamType });
      } catch (error) {
        throw generateError_(error);
      }
    }
    // 远端渲染设置
    setRemoteRenderParams(userId, streamType, params) {
      try {
        if (!userId || streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub) {
          throw new TrtcError({
            code: TXLiteJSError.INVALID_PARAMETER,
            message: `${NAME.LOG_PREFIX} please check the snapshotVideo method parameters`
          });
        }
        const { rotation = TRTCVideoRotation.TRTCVideoRotation_0, fillMode = TRTCVideoFillMode.TRTCVideoFillMode_Fill, mirrorType = TRTCVideoMirrorType.TRTCVideoMirrorType_Auto } = params;
        TrtcNativeTrtcCloudModule.setRemoteRenderParams({
          userId,
          streamType,
          rotation,
          fillMode,
          mirrorType
        });
      } catch (error) {
        throw generateError_(error);
      }
    }
    // 设置视频编码器输出的画面方向
    setVideoEncoderRotation(rotation) {
      if (typeof rotation !== NAME.NUMBER) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setVideoEncoderRotation method parameter`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setVideoEncoderRotation(rotation);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // 设置编码器输出的画面镜像模式
    setVideoEncoderMirror(mirror) {
      if (typeof mirror !== NAME.BOOLEAN) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setVideoEncoderMirror method parameter`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setVideoEncoderMirror(mirror);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // 设置重力感应的适配模式
    setGSensorMode(mode) {
      if (typeof mode !== NAME.NUMBER) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setGSensorMode method parameter`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setGSensorMode(mode);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // 截图
    snapshotVideo(userId, streamType, sourceType) {
      if (streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the snapshotVideo method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.snapshotVideo({ userId: userId || null, streamType, sourceType });
      } catch (error) {
        throw generateError_(error);
      }
    }
    startLocalAudio(quality = TRTCAudioQuality.TRTCAudioQualityDefault) {
      if (quality !== TRTCAudioQuality.TRTCAudioQualitySpeech && quality !== TRTCAudioQuality.TRTCAudioQualityDefault && quality !== TRTCAudioQuality.TRTCAudioQualityMusic) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the startLocalAudio method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.startLocalAudio(quality);
      } catch (error) {
        throw generateError_(error);
      }
    }
    stopLocalAudio() {
      try {
        TrtcNativeTrtcCloudModule.stopLocalAudio();
      } catch (error) {
        throw generateError_(error);
      }
    }
    muteLocalAudio(mute) {
      if (typeof mute !== NAME.BOOLEAN) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the muteLocalAudio method parameters, mute type is a ${typeof mute} not a ${NAME.BOOLEAN}`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.muteLocalAudio(!!mute);
      } catch (error) {
        throw generateError_(error);
      }
    }
    muteRemoteAudio(userId, mute) {
      if (typeof mute !== NAME.BOOLEAN || !userId) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the muteRemoteAudio method parameters`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.muteRemoteAudio({ userId, mute: !!mute });
      } catch (error) {
        throw generateError_(error);
      }
    }
    muteAllRemoteAudio(mute) {
      if (typeof mute !== NAME.BOOLEAN) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the muteAllRemoteAudio method parameters, mute type is a ${typeof mute} not a ${NAME.BOOLEAN}`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.muteAllRemoteAudio(!!mute);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setAudioRoute(route) {
      if (route !== TRTCAudioRoute.TRTCAudioRouteSpeaker && route !== TRTCAudioRoute.TRTCAudioRouteEarpiece) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setAudioRoute method parameter, route is not of TRTCAudioRoute`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setAudioRoute(route);
      } catch (error) {
        throw generateError_(error);
      }
    }
    enableAudioVolumeEvaluation(interval) {
      if (typeof interval !== NAME.NUMBER) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the enableAudioVolumeEvaluation method parameter, interval type is a ${typeof interval} not a ${NAME.NUMBER}`
        });
      }
      try {
        interval > 0 && TrtcNativeTrtcCloudModule.enableAudioVolumeEvaluation(interval);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // ///////////////////////////////////////////////////////////////////////////////
    //
    //                      美颜 + 水印
    //
    // ///////////////////////////////////////////////////////////////////////////////
    setBeautyStyle(beautyStyle) {
      if (beautyStyle !== TRTCBeautyStyle.TRTCBeautyStyleSmooth && beautyStyle !== TRTCBeautyStyle.TRTCBeautyStyleNature && beautyStyle !== TRTCBeautyStyle.TRTCBeautyStylePitu) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setBeautyStyle method parameter, beautyStyle is not of TRTCBeautyStyle`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setBeautyStyle(beautyStyle);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setBeautyLevel(beautyLevel) {
      if (typeof beautyLevel !== NAME.NUMBER || (beautyLevel < 0 || beautyLevel > 9)) {
        throw new TrtcError({
          code: TXLiteJSError.INVALID_PARAMETER,
          message: `${NAME.LOG_PREFIX} please check the setBeautyLevel method parameter, beautyLevel should in the range 0-9`
        });
      }
      try {
        TrtcNativeTrtcCloudModule.setBeautyLevel(beautyLevel);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // ///////////////////////////////////////////////////////////////////////////////
    //
    //                      背景音效
    //
    // ///////////////////////////////////////////////////////////////////////////////
    startPlayMusic(musicParam) {
      try {
        const { id = 0 } = musicParam || {};
        TXAudioEffectManagerModule.startPlayMusic(Object.assign(Object.assign({}, musicParam), { ID: id }));
      } catch (error) {
        throw generateError_(error);
      }
    }
    stopPlayMusic(id) {
      try {
        TXAudioEffectManagerModule.stopPlayMusic(id);
      } catch (error) {
        throw generateError_(error);
      }
    }
    pausePlayMusic(id) {
      try {
        TXAudioEffectManagerModule.pausePlayMusic(id);
      } catch (error) {
        throw generateError_(error);
      }
    }
    resumePlayMusic(id) {
      try {
        TXAudioEffectManagerModule.resumePlayMusic(id);
      } catch (error) {
        throw generateError_(error);
      }
    }
    // ///////////////////////////////////////////////////////////////////////////////
    //
    //                      屏幕分享
    //
    // ///////////////////////////////////////////////////////////////////////////////
    setSubStreamEncoderParam(param) {
      try {
        TrtcNativeTrtcCloudModule.setSubStreamEncoderParam(param);
      } catch (error) {
        throw generateError_(error);
      }
    }
    startScreenCapture(streamType = TRTCVideoStreamType.TRTCVideoStreamTypeSub, encParams = {}, shareParams = {}) {
      try {
        let platform = uni.getSystemInfoSync().platform;
        if (streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeSub && streamType !== TRTCVideoStreamType.TRTCVideoStreamTypeBig) {
          streamType = TRTCVideoStreamType.TRTCVideoStreamTypeSub;
        }
        const { enableForegroundService = true, appGroup } = shareParams;
        const screenCaptureParams = Object.assign({ streamType }, encParams);
        if (platform === NAME.ANDROID) {
          TrtcNativeTrtcCloudModule.startScreenCapture(Object.assign(Object.assign({}, screenCaptureParams), { enableForegroundService }));
        }
        if (platform === NAME.IOS) {
          if (typeof appGroup === "string" && appGroup.length) {
            const params = { streamType, encParams, appGroup };
            TrtcNativeTrtcCloudModule.startScreenCaptureByReplaykit(params);
          } else {
            TrtcNativeTrtcCloudModule.startScreenCaptureInApp(screenCaptureParams);
          }
        }
      } catch (error) {
        throw generateError_(error);
      }
    }
    stopScreenCapture() {
      try {
        TrtcNativeTrtcCloudModule.stopScreenCapture();
      } catch (error) {
        throw generateError_(error);
      }
    }
    pauseScreenCapture() {
      try {
        TrtcNativeTrtcCloudModule.pauseScreenCapture();
      } catch (error) {
        throw generateError_(error);
      }
    }
    resumeScreenCapture() {
      try {
        TrtcNativeTrtcCloudModule.resumeScreenCapture();
      } catch (error) {
        throw generateError_(error);
      }
    }
    callExperimentalAPI(params) {
      try {
        TrtcNativeTrtcCloudModule.callExperimentalAPI(params);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setSystemVolumeType(type) {
      try {
        TrtcNativeTrtcCloudModule.setSystemVolumeType(type);
      } catch (error) {
        throw generateError_(error);
      }
    }
    setVideoMuteImage(fps, image) {
      const params = {
        fps,
        filePath: image
      };
      try {
        TrtcNativeTrtcCloudModule.setVideoMuteImage(params);
      } catch (error) {
        throw generateError_(error);
      }
    }
    enableEncSmallVideoStream(enable, smallVideoEncParam) {
      const params = Object.assign({ enable }, smallVideoEncParam);
      try {
        TrtcNativeTrtcCloudModule.enableEncSmallVideoStream(params);
      } catch (error) {
        throw generateError_(error);
      }
    }
    sendCustomCmdMsg(params) {
      try {
        TrtcNativeTrtcCloudModule.sendCustomCmdMsg(params);
      } catch (error) {
        throw generateError_(error);
      }
    }
  }
  const version = "1.4.5";
  class TrtcCloud {
    /**
     * 创建 TrtcCloud 单例
     *
     * @static
     * @memberof TrtcCloud
     * @example
     * TrtcCloud.createInstance();
     */
    static createInstance() {
      formatAppLog("log", "at TrtcCloud/lib/index.js:20", "----------------------------------------------------------------");
      formatAppLog("log", "at TrtcCloud/lib/index.js:21", `                        SDK ${version}                    `);
      formatAppLog("log", "at TrtcCloud/lib/index.js:22", "----------------------------------------------------------------");
      return TrtcCloudImpl._createInstance();
    }
    /**
     * 销毁 TrtcCloud 单例
     *
     * @static
     * @memberof TrtcCloud
     * @example
     * TrtcCloud.destroyInstance();
     */
    static destroyInstance() {
      return TrtcCloudImpl._destroyInstance();
    }
    /**
     * 设置 TrtcCloud 事件监听
     *
     * @param {String} event 事件名称
     * @param {Function} callback 事件回调
     * @memberof TrtcCloud
     *
     * @example
     * this.trtcCloud = TrtcCloud.createInstance(); // 创建 trtcCloud 实例
     * this.trtcCloud.on('onEnterRoom', (res) => {});
     */
    on(event, callback) {
      return TrtcCloudImpl._getInstance().on(event, callback);
    }
    /**
     * 取消事件绑定<br>
     *
     * @param {String} event 事件名称，传入通配符 '*' 会解除所有事件绑定。
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.off('onEnterRoom');
     *
     * this.trtcCloud.off('*'); // 取消所有绑定的事件
     */
    off(event) {
      return TrtcCloudImpl._getInstance().off(event);
    }
    /**
     * 进房<br>
     * 调用接口后，您会收到来自 TRTCCallback 中的 [onEnterRoom(result)]{@link TRTCCallback#onEnterRoom} 回调
     * 如果加入成功，result 会是一个正数（result > 0），表示加入房间所消耗的时间，单位是毫秒（ms）。<br>
     * 如果加入失败，result 会是一个负数（result < 0），表示进房失败的错误码。
     *
     * * 参数 scene 的枚举值如下：
     * - {@link TRTCAppSceneVideoCall}：<br>
     *          视频通话场景，支持720P、1080P高清画质，单个房间最多支持300人同时在线，最高支持50人同时发言。<br>
     *          适合：[1对1视频通话]、[300人视频会议]、[在线问诊]、[视频聊天]、[远程面试]等。<br>
     * - {@link TRTCAppSceneAudioCall}：<br>
     *          语音通话场景，支持 48kHz，支持双声道。单个房间最多支持300人同时在线，最高支持50人同时发言。<br>
     *          适合：[1对1语音通话]、[300人语音会议]、[语音聊天]、[语音会议]、[在线狼人杀]等。<br>
     * - {@link TRTCAppSceneLIVE}：<br>
     *          视频互动直播，支持平滑上下麦，切换过程无需等待，主播延时小于300ms；支持十万级别观众同时播放，播放延时低至1000ms。<br>
     *          适合：[视频低延时直播]、[十万人互动课堂]、[视频直播 PK]、[视频相亲房]、[互动课堂]、[远程培训]、[超大型会议]等。<br>
     * - {@link TRTCAppSceneVoiceChatRoom}：<br>
     *          语音互动直播，支持平滑上下麦，切换过程无需等待，主播延时小于300ms；支持十万级别观众同时播放，播放延时低至1000ms。<br>
     *          适合：[语音低延时直播]、[语音直播连麦]、[语聊房]、[K 歌房]、[FM 电台]等。<br>
     *
     * **Note:**
     * 1. 当 scene 选择为 TRTCAppSceneLIVE 或 TRTCAppSceneVoiceChatRoom 时，您必须通过 TRTCParams 中的 role 字段指定当前用户的角色。
     * 2. 不管进房是否成功，enterRoom 都必须与 exitRoom 配对使用，在调用 `exitRoom` 前再次调用 `enterRoom` 函数会导致不可预期的错误问题。
     *
     * @param {TRTCParams} params - 进房参数
     * @param {Number} params.sdkAppId      - 应用标识（必填）
     * @param {String} params.userId        - 用户标识（必填）
     * @param {String} params.userSig       - 用户签名（必填）
     * @param {Number} params.roomId        - 房间号码, roomId 和 strRoomId 必须填一个, 若您选用 strRoomId，则 roomId 需要填写为0。
     * @param {String} params.strRoomId     - 字符串房间号码 [选填]，在同一个房间内的用户可以看到彼此并进行视频通话, roomId 和 strRoomId 必须填一个。若两者都填，则优先选择 roomId
     * @param {TRTCRoleType} params.role    - 直播场景下的角色，默认值：主播
     * - TRTCRoleAnchor: 主播，可以上行视频和音频，一个房间里最多支持50个主播同时上行音视频。
     * - TRTCRoleAudience: 观众，只能观看，不能上行视频和音频，一个房间里的观众人数没有上限。
     * @param {String=} params.privateMapKey - 房间签名（非必填）
     * @param {String=} params.businessInfo  - 业务数据（非必填）
     * @param {String=} params.streamId      - 自定义 CDN 播放地址（非必填）
     * @param {String=} params.userDefineRecordId - 设置云端录制完成后的回调消息中的 "userdefinerecordid" 字段内容，便于您更方便的识别录制回调（非必填）
     * @param {TRTCAppScene} scene 应用场景，目前支持视频通话（TRTCAppSceneVideoCall）、语音通话（TRTCAppSceneAudioCall）、在线直播（TRTCAppSceneLIVE）、语音聊天室（VTRTCAppSceneVoiceChatRoom）四种场景，
     * 详见 [TrtcDefines] 中 TRTCAppScene 参数定义
     *
     * @memberof TrtcCloud
     * @example
     * import { TRTCAppScene } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud = TrtcCloud.createInstance(); // 创建实例，只需创建一次
     * const params = {
     *   sdkAppId: 0,
     *   userId: 'xxx',
     *   roomId: 12345,
     *   userSig: 'xxx'
     * };
     * this.trtcCloud.enterRoom(params, TRTCAppScene.TRTCAppSceneVideoCall);
     */
    enterRoom(params, scene) {
      return TrtcCloudImpl._getInstance().enterRoom(params, scene);
    }
    /**
     * 退房<br>
     * 执行退出房间的相关逻辑释放资源后，SDK 会通过 `onExitRoom()` 回调通知到您
     *
     * **Note:**
     * 1. 如果您要再次调用 `enterRoom()` 或者切换到其它的音视频 SDK，请等待 `onExitRoom()` 回调到来后再执行相关操作，否则可能会遇到如摄像头、麦克风设备被强占等各种异常问题。
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.exitRoom();
     */
    exitRoom() {
      return TrtcCloudImpl._getInstance().exitRoom();
    }
    /**
     * 切换角色，仅适用于直播场景（TRTCAppSceneLIVE 和 TRTCAppSceneVoiceChatRoom）
     *
     * 在直播场景下，一个用户可能需要在“观众”和“主播”之间来回切换。
     * 您可以在进房前通过 TRTCParams 中的 role 字段确定角色，也可以通过 switchRole 在进房后切换角色。
     *
     * @param {TRTCRoleType} role - 目标角色，默认为主播
     * - TRTCRoleAnchor: 主播，可以上行视频和音频，一个房间里最多支持50个主播同时上行音视频。
     * - TRTCRoleAudience: 观众，只能观看，不能上行视频和音频，一个房间里的观众人数没有上限。
     *
     * @memberof TrtcCloud
     * @example
     * import { TRTCRoleType } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.switchRole(TRTCRoleType.TRTCRoleAudience);
     */
    switchRole(role) {
      return TrtcCloudImpl._getInstance().switchRole(role);
    }
    /**
     * 请求跨房通话
     *
     * 默认情况下，只有同一个房间中的用户之间可以进行音视频通话，不同的房间之间的音视频流是相互隔离的。
     * 使用该接口让身处两个不同房间中的主播进行跨房间的音视频流分享，从而让每个房间中的观众都能观看到这两个主播的音视频。
     * 跨房通话的请求结果会通过监听 [onConnectOtherRoom](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TRTCCallback.html#event:onConnectOtherRoom) 事件通知给您。
     *
     * @param {Object} params - 跨房通话参数
     * - 如果对端的房间号为数字，那么传入的参数为 roomId。
     * - 如果对端的房间号为字符串，那么传入的参数为 strRoomId。
     * - 针对对端的房间号类型传递对应参数，不需要两个同时传递。具体请看 example 的使用。
     * @param {Number} params.roomId 跨房通话时对端的数字房间号 roomId(与 strRoomId 选填其中一个，不可同时传递)
     * @param {String} params.strRoomId 跨房通话时对端的字符串房间号 strRoomId(与 roomId 选填其中一个，不可同时传递)
     * @param {String} params.userId 跨房通话时对端的 userId(必填)
     *
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.connectOtherRoom({"roomId": 1233, "userId": "user_11"});
     * this.trtcCloud.connectOtherRoom({"strRoomId": "1233", "userId": "user_22"});
     */
    connectOtherRoom(params) {
      return TrtcCloudImpl._getInstance().connectOtherRoom(params);
    }
    /**
     * 退出跨房通话
     *
     * 退出跨房通话的请求结果会通过监听 [onDisconnectOtherRoom](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TRTCCallback.html#event:onDisconnectOtherRoom) 事件通知给您。
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.disconnectOtherRoom();
     */
    disconnectOtherRoom() {
      return TrtcCloudImpl._getInstance().disconnectOtherRoom();
    }
    /**
     * 开启本地视频的预览画面<br>
     * 当开始渲染首帧摄像头画面时，您会收到 `onFirstVideoFrame(null)` 回调
     *
     * @param {Boolean} isFrontCamera 前置、后置摄像头，true：前置摄像头；false：后置摄像头，**默认为 true**
     * @param {String=} viewId 用于承载视频画面的渲染控件，使用原生插件中的 TRTCCloudUniPlugin-TXLocalViewComponent component，需要提供 viewId 属性值，例如 viewId=userId
     * @memberof TrtcCloud
     * @example
     * // 预览本地画面
     * const viewId = this.userId;
     * this.trtcCloud.startLocalPreview(true, viewId);
     */
    startLocalPreview(isFrontCamera = true, viewId) {
      return TrtcCloudImpl._getInstance().startLocalPreview(isFrontCamera, viewId);
    }
    /**
     * 设置视频编码器的编码参数
     * - 该设置能够决定远端用户看到的画面质量，同时也能决定云端录制出的视频文件的画面质量。
     * @param {TRTCVideoEncParam} param 用于设置视频编码器的相关参数
     * @memberof TrtcCloud
     * @example
     *
     * import { TRTCVideoResolution, TRTCVideoResolutionMode, TRTCVideoEncParam } from '@/TrtcCloud/lib/TrtcDefines';
     * const videoResolution = TRTCVideoResolution.TRTCVideoResolution_480_360;
     * const videoResolutionMode = TRTCVideoResolutionMode.TRTCVideoResolutionModeLandscape; // 横屏采集
     * const videoFps = 15;
     * const videoBitrate = 900;
     * const minVideoBitrate = 200;
     * const enableAdjustRes = false;
     * // const param = new TRTCVideoEncParam(videoResolution, videoResolutionMode, videoFps, videoBitrate, minVideoBitrate, enableAdjustRes); // v1.1.0 方式
     *
     * const param = { // v1.2.0 以上版本支持的方式
     *  videoResolution,
     *  videoResolutionMode,
     *  videoFps,
     *  videoBitrate,
     *  minVideoBitrate,
     *  enableAdjustRes,
     * };
     *
     * this.trtcCloud.setVideoEncoderParam(param);
     */
    setVideoEncoderParam(param) {
      return TrtcCloudImpl._getInstance().setVideoEncoderParam(param);
    }
    /**
     * 切换前置或后置摄像头
     *
     * @param {Boolean} isFrontCamera 前置、后置摄像头，true：前置摄像头；false：后置摄像头
     * @memberof TrtcCloud
     * @example
     * // 切换前置或后置摄像头
     * const isFrontCamera = true;
     * this.trtcCloud.switchCamera(isFrontCamera);
     */
    switchCamera(isFrontCamera) {
      return TrtcCloudImpl._getInstance().switchCamera(isFrontCamera);
    }
    /**
     * 停止本地视频采集及预览
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.stopLocalPreview();
     */
    stopLocalPreview() {
      return TrtcCloudImpl._getInstance().stopLocalPreview();
    }
    /**
     * 设置本地画面的渲染参数，可设置的参数包括有：画面的旋转角度、填充模式以及左右镜像等。
     * @param {TRTCRenderParams} params - 本地图像的参数
     * @param {TRTCVideoRotation} params.rotation - 图像的顺时针旋转角度，支持90、180以及270旋转角度，默认值：TRTCVideoRotation.TRTCVideoRotation_0
     * @param {TRTCVideoFillMode} params.fillMode - 视频画面填充模式，填充（画面可能会被拉伸裁剪）或适应（画面可能会有黑边），默认值：TRTCVideoFillMode.TRTCVideoFillMode_Fill
     * @param {TRTCVideoMirrorType} params.mirrorType - 画面镜像模式，默认值：TRTCVideoMirrorType.TRTCVideoMirrorType_Auto
     *
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoRotation, TRTCVideoFillMode, TRTCVideoMirrorType } from '@/TrtcCloud/lib/TrtcDefines';
     * const renderParams = {
     *  rotation: TRTCVideoRotation.TRTCVideoRotation_0,
     *  fillMode: TRTCVideoFillMode.TRTCVideoFillMode_Fill,
     *  mirrorType: TRTCVideoMirrorType.TRTCVideoMirrorType_Auto
     * };
     * this.trtcCloud.setLocalRenderParams(renderParams);
     */
    setLocalRenderParams(params) {
      return TrtcCloudImpl._getInstance().setLocalRenderParams(params);
    }
    /**
     * 暂停/恢复发布本地的视频流
     *
     * 该接口可以暂停（或恢复）发布本地的视频画面，暂停之后，同一房间中的其他用户将无法继续看到自己画面。 该接口在指定 TRTCVideoStreamTypeBig 时等效于 start/stopLocalPreview 这两个接口，但具有更好的响应速度。 因为 start/stopLocalPreview 需要打开和关闭摄像头，而打开和关闭摄像头都是硬件设备相关的操作，非常耗时。 相比之下，muteLocalVideo 只需要在软件层面对数据流进行暂停或者放行即可，因此效率更高，也更适合需要频繁打开关闭的场景。 当暂停/恢复发布指定 TRTCVideoStreamTypeBig 后，同一房间中的其他用户将会收到 onUserVideoAvailable 回调通知。 当暂停/恢复发布指定 TRTCVideoStreamTypeSub 后，同一房间中的其他用户将会收到 onUserSubStreamAvailable 回调通知。
     * @param {Number} streamType 要暂停/恢复的视频流类型（仅支持 TRTCVideoStreamTypeBig 和 TRTCVideoStreamTypeSub）
     * @param {Boolean} mute - true：屏蔽；false：开启，默认值：false
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.muteLocalVideo(TRTCVideoStreamType.TRTCVideoStreamTypeBig, true);
     */
    muteLocalVideo(streamType, mute) {
      return TrtcCloudImpl._getInstance().muteLocalVideo(streamType, mute);
    }
    /**
     * 显示远端视频或辅流<br>
     *
     * @param {String} userId 指定远端用户的 userId
     * @param {Number} streamType 指定要观看 userId 的视频流类型
     * - 高清大画面：TRTCVideoStreamType.TRTCVideoStreamTypeBig
     * - 低清小画面：TRTCVideoStreamType.TRTCVideoStreamTypeSmall
     * - 辅流（屏幕分享）：TRTCVideoStreamType.TRTCVideoStreamTypeSub
     * @param {String} viewId 用于承载视频画面的渲染控件，使用原生插件中的 TRTCCloudUniPlugin-TXRemoteViewComponent component，需要提供 viewId 属性值，例如 viewId=userId
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoStreamType } from '@/TrtcCloud/lib/TrtcDefines';
     * const viewId = this.remoteUserId;
     * this.trtcCloud.startRemoteView(userId, TRTCVideoStreamType.TRTCVideoStreamTypeBig, viewId);
     */
    startRemoteView(userId, streamType, viewId) {
      return TrtcCloudImpl._getInstance().startRemoteView(userId, streamType, viewId);
    }
    /**
     * 停止显示远端视频画面，同时不再拉取该远端用户的视频数据流<br>
     * 指定要停止观看的 userId 的视频流类型
     *
     * @param {String} userId 指定的远端用户 ID
     * @param {Number} streamType
     * - 高清大画面：TRTCVideoStreamType.TRTCVideoStreamTypeBig
     * - 低清小画面：TRTCVideoStreamType.TRTCVideoStreamTypeSmall
     * - 辅流（屏幕分享）：TRTCVideoStreamType.TRTCVideoStreamTypeSub
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoStreamType } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.stopRemoteView(remoteUserId, TRTCVideoStreamType.TRTCVideoStreamTypeBig);
     */
    stopRemoteView(userId, streamType) {
      return TrtcCloudImpl._getInstance().stopRemoteView(userId, streamType);
    }
    /**
     * 设置远端画面的渲染参数，可设置的参数包括有：画面的旋转角度、填充模式以及左右镜像等。
     * @param {String} userId 远端用户 ID
     * @param {Number} streamType 可以设置为主路画面（TRTCVideoStreamTypeBig）或辅路画面（TRTCVideoStreamTypeSub）
     * @param {TRTCRenderParams} params - 图像的参数
     * @param {TRTCVideoRotation} params.rotation - 图像的顺时针旋转角度，支持90、180以及270旋转角度，默认值：TRTCVideoRotation.TRTCVideoRotation_0
     * @param {TRTCVideoFillMode} params.fillMode - 视频画面填充模式，填充（画面可能会被拉伸裁剪）或适应（画面可能会有黑边），默认值：TRTCVideoFillMode.TRTCVideoFillMode_Fill
     * @param {TRTCVideoMirrorType} params.mirrorType - 画面镜像模式，默认值：TRTCVideoMirrorType.TRTCVideoMirrorType_Auto
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoRotation, TRTCVideoFillMode, TRTCVideoMirrorType } from '@/TrtcCloud/lib/TrtcDefines';
     * const renderParams = {
     *  rotation: TRTCVideoRotation.TRTCVideoRotation_0,
     *  fillMode: TRTCVideoFillMode.TRTCVideoFillMode_Fill,
     *  mirrorType: TRTCVideoMirrorType.TRTCVideoMirrorType_Auto
     * };
     * this.trtcCloud.setRemoteRenderParams(userId, TRTCVideoStreamType.TRTCVideoStreamTypeBig, renderParams);
     */
    setRemoteRenderParams(userId, streamType, params) {
    }
    /**
     * 设置视频编码器输出的画面方向<br>
     * 该设置不影响本地画面的预览方向，但会影响房间中其他用户所观看到（以及云端录制文件）的画面方向。
     * 当用户将手机或 Pad 上下颠倒时，由于摄像头的采集方向没有变，所以房间中其他用户所看到的画面会变成上下颠倒的，
     * 在这种情况下，您可以通过调用该接口将 SDK 编码出的画面方向旋转180度，如此一来，房间中其他用户所看到的画面可保持正常的方向。
     * 如果您希望实现上述这种友好的交互体验，我们更推荐您直接调用 setGSensorMode 实现更加智能的方向适配，无需您手动调用本接口。
     * @param {Number} rotation 目前支持 0、90、180、270 两个旋转角度，默认值：TRTCVideoRotation_0，即不旋转。
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoRotation } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.setVideoEncoderRotation(TRTCVideoRotation.TRTCVideoRotation_90);
     */
    setVideoEncoderRotation(rotation) {
      return TrtcCloudImpl._getInstance().setVideoEncoderRotation(rotation);
    }
    /**
     * 设置编码器输出的画面镜像模式
     * @param {Boolean} mirror 是否开启远端镜像，true：开启远端画面镜像；false：关闭远端画面镜像，默认值：false。
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.setVideoEncoderMirror(true);
     */
    setVideoEncoderMirror(mirror) {
      return TrtcCloudImpl._getInstance().setVideoEncoderMirror(mirror);
    }
    /**
     * 设置重力感应的适配模式<br>
     * 您可以通过本接口实现如下这种友好的交互体验：
     * 当用户将手机或 Pad 上下颠倒时，由于摄像头的采集方向没有变，所以房间中其他用户所看到的画面会变成上下颠倒的，
     * 在这种情况下，您可以通过调用该接口让 SDK 根据设备陀螺仪的朝向自动调整本地画面和编码器输出画面的旋转方向，以使远端观众可以看到正常朝向的画面。
     * @param {Number} mode 重力感应模式，详情请参见 TRTCGSensorMode，默认值：TRTCGSensorMode_UIAutoLayout。。
     * @memberof TrtcCloud
     * @example
     * import { TRTCGSensorMode } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.setGSensorMode(TRTCGSensorMode.TRTC_GSENSOR_MODE_DISABLE);
     */
    setGSensorMode(mode) {
      return TrtcCloudImpl._getInstance().setGSensorMode(mode);
    }
    /**
     * 视频画面截图
     *
     * 您可以通过本接口截取本地的视频画面，远端用户的主路画面以及远端用户的辅路（屏幕分享）画面。
     *
     * @param {String | null} userId 用户 ID，如指定 null 表示截取本地的视频画面
     * @param {Number} streamType 视频流类型，可选择截取主路画面（TRTCVideoStreamTypeBig，常用于摄像头）或辅路画面（TRTCVideoStreamTypeSub，常用于屏幕分享）
     * @param {TRTCSnapshotSourceType} sourceType 画面来源，可选择截取视频流画面（TRTCSnapshotSourceTypeStream）或视频渲染画面（TRTCSnapshotSourceTypeView），前者一般更清晰
     *
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoStreamType } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.snapshotVideo(null, TRTCVideoStreamType.TRTCVideoStreamTypeBig, TRTCSnapshotSourceType.TRTCSnapshotSourceTypeStream); // 截取本地视频流画面
     * this.trtcCloud.snapshotVideo(this.remoteUserId, TRTCVideoStreamType.TRTCVideoStreamTypeBig, TRTCSnapshotSourceType.TRTCSnapshotSourceTypeView); // 截取远端指定用户视频渲染画面
     */
    snapshotVideo(userId, streamType, sourceType) {
      return TrtcCloudImpl._getInstance().snapshotVideo(userId, streamType, sourceType);
    }
    /**
     * 开启本地音频的采集和上行, 并设置音频质量<br>
     * 该函数会启动麦克风采集，并将音频数据传输给房间里的其他用户。 SDK 不会默认开启本地音频采集和上行，您需要调用该函数开启，否则房间里的其他用户将无法听到您的声音<br>
     * 主播端的音质越高，观众端的听感越好，但传输所依赖的带宽也就越高，在带宽有限的场景下也更容易出现卡顿
     *
     * @param {TRTCAudioQuality} quality 声音音质
     * - TRTCAudioQualitySpeech，流畅：采样率：16k；单声道；音频裸码率：16kbps；适合语音通话为主的场景，比如在线会议，语音通话。
     * - TRTCAudioQualityDefault，默认：采样率：48k；单声道；音频裸码率：50kbps；SDK 默认的音频质量，如无特殊需求推荐选择之。
     * - TRTCAudioQualityMusic，高音质：采样率：48k；双声道 + 全频带；音频裸码率：128kbps；适合需要高保真传输音乐的场景，比如在线K歌、音乐直播等
     * @memberof TrtcCloud
     * @example
     * import { TRTCAudioQuality } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.startLocalAudio(TRTCAudioQuality.TRTCAudioQualityDefault);
     */
    startLocalAudio(quality) {
      return TrtcCloudImpl._getInstance().startLocalAudio(quality);
    }
    /**
     * 关闭本地音频的采集和上行<br>
     * 当关闭本地音频的采集和上行，房间里的其它成员会收到 `onUserAudioAvailable(false)` 回调通知
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.stopLocalAudio();
     */
    stopLocalAudio() {
      return TrtcCloudImpl._getInstance().stopLocalAudio();
    }
    /**
     * 静音本地的音频
     *
     * 当静音本地音频后，房间里的其它成员会收到 onUserAudioAvailable(false) 回调通知。
     * 与 stopLocalAudio 不同之处在于，muteLocalAudio 并不会停止发送音视频数据，而是会继续发送码率极低的静音包。
     * 在对录制质量要求很高的场景中，选择 muteLocalAudio 是更好的选择，能录制出兼容性更好的 MP4 文件。
     * 这是由于 MP4 等视频文件格式，对于音频的连续性是要求很高的，简单粗暴地 stopLocalAudio 会导致录制出的 MP4 不易播放。
     *
     * @param {Boolean} mute - true：屏蔽；false：开启，默认值：false
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.muteLocalAudio(true);
     */
    muteLocalAudio(mute) {
      return TrtcCloudImpl._getInstance().muteLocalAudio(mute);
    }
    /**
     * 静音掉某一个用户的声音，同时不再拉取该远端用户的音频数据流
     *
     * @param {String}  userId - 用户 ID
     * @param {Boolean} mute   - true：静音；false：非静音
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.muteRemoteAudio('denny', true);
     */
    muteRemoteAudio(userId, mute) {
      return TrtcCloudImpl._getInstance().muteRemoteAudio(userId, mute);
    }
    /**
     * 静音掉所有用户的声音，同时不再拉取该远端用户的音频数据流
     *
     * @param {Boolean} mute - true：静音；false：非静音
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.muteAllRemoteAudio(true);
     */
    muteAllRemoteAudio(mute) {
      return TrtcCloudImpl._getInstance().muteAllRemoteAudio(mute);
    }
    /**
     * 设置音频路由
     *
     * 设置“音频路由”，即设置声音是从手机的扬声器还是从听筒中播放出来，因此该接口仅适用于手机等移动端设备。 手机有两个扬声器：一个是位于手机顶部的听筒，一个是位于手机底部的立体声扬声器。
     * 设置音频路由为听筒时，声音比较小，只有将耳朵凑近才能听清楚，隐私性较好，适合用于接听电话。 设置音频路由为扬声器时，声音比较大，不用将手机贴脸也能听清，因此可以实现“免提”的功能。
     *
     * @param {TRTCAudioRoute} route 音频路由，即声音由哪里输出（扬声器、听筒）, 默认值：TRTCAudioRoute.TRTCAudioRouteSpeaker（扬声器）,
     * @memberof TrtcCloud
     * @example
     * import { TRTCAudioRoute } from '@/TrtcCloud/lib/TrtcDefines';
     * this.trtcCloud.setAudioRoute(TRTCAudioRoute.TRTCAudioRouteSpeaker); // TRTCAudioRoute.TRTCAudioRouteEarpiece (听筒)
     */
    setAudioRoute(route) {
      return TrtcCloudImpl._getInstance().setAudioRoute(route);
    }
    /**
     * 启用或关闭音量大小提示
     *
     * 开启此功能后，SDK 会在 onUserVoiceVolume() 中反馈对每一路声音音量大小值的评估。
     *
     * **Note:**
     * - 如需打开此功能，请在 startLocalAudio 之前调用才可以生效。
     *
     * @param {Number} interval - 设置 onUserVoiceVolume 回调的触发间隔，单位为ms，最小间隔为100ms，如果小于等于0则会关闭回调，建议设置为300ms
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.enableAudioVolumeEvaluation(300);
     */
    enableAudioVolumeEvaluation(interval) {
      return TrtcCloudImpl._getInstance().enableAudioVolumeEvaluation(interval);
    }
    /////////////////////////////////////////////////////////////////////////////////
    //
    //                      屏幕分享
    //
    /////////////////////////////////////////////////////////////////////////////////
    /**
     * 设置屏幕分享（即辅路）的视频编码参数
     *
     * 该接口可以设定远端用户所看到的屏幕分享（即辅路）的画面质量，同时也能决定云端录制出的视频文件中屏幕分享的画面质量。 请注意如下两个接口的差异：
     *  - setVideoEncoderParam 用于设置主路画面（TRTCVideoStreamTypeBig，一般用于摄像头）的视频编码参数。
     *  - setSubStreamEncoderParam 用于设置辅路画面（TRTCVideoStreamTypeSub，一般用于屏幕分享）的视频编码参数。
     *
     * **Note:**
     *  - 即使您使用主路传输屏幕分享（在调用 startScreenCapture 时设置 type=TRTCVideoStreamTypeBig），依然要使用 setSubStreamEncoderParam 设定屏幕分享的编码参数，而不要使用 setVideoEncoderParam
     * @param {TRTCVideoEncParam} param	辅流编码参数，详情请参考 TRTCVideoEncParam。
     * @memberof TrtcCloud
     * @example
     * const params = {
     *   videoResolution: TRTCVideoResolution.TRTCVideoResolution_640_360,
     *   videoResolutionMode: TRTCVideoResolutionMode.TRTCVideoResolutionModePortrait,
     *   videoFps: 15,
     *   videoBitrate: 900,
     *   minVideoBitrate: 200,
     *   enableAdjustRes: false,
     * };
     * this.trtcCloud.setSubStreamEncoderParam(params);
     */
    setSubStreamEncoderParam(param) {
      return TrtcCloudImpl._getInstance().setSubStreamEncoderParam(param);
    }
    /**
     * 启动屏幕分享
     *
     * **Note:**
     *  - 一个用户同时最多只能上传一条主路（TRTCVideoStreamTypeBig）画面和一条辅路（TRTCVideoStreamTypeSub）画面，
     * 默认情况下，屏幕分享使用辅路画面，如果使用主路画面，建议您提前停止摄像头采集（stopLocalPreview）避免相互冲突。
     *  - **仅支持 iOS 13.0 及以上系统，进行应用内的屏幕分享；若要应用外屏幕分享，需填写 shareParams.appGroup 字段。**
     *  - **Android: UniApp 使用 SDK 内置的前台服务时，只需要将接口参数 enableForegroundService 设置为 true。**
     *  - **Android: UniApp 自己启动前台，需要在 mediaProject 类型的前台服务成功后再启动屏幕分享。**
     *
     * @param {Number} streamType 屏幕分享使用的线路，可以设置为主路（TRTCVideoStreamTypeBig）或者辅路（TRTCVideoStreamTypeSub），推荐使用
     * @param {TRTCVideoEncParam} encParams 屏幕分享的画面编码参数，可以设置为 null，表示让 SDK 选择最佳的编码参数（分辨率、码率等）。即使在调用 startScreenCapture 时设置 type=TRTCVideoStreamTypeBig，依然可以使用此接口更新屏幕分享的编码参数。
     * @param {TRTCScreenShareParams} shareParams 您可以通过其中的 enableForegroundService 参数启用 SDK 内置的前台服务； 当 appGroup 正确填写时，会开启 iOS 系统屏幕分享；如果不填写 appGroup, 则默认使用应用内屏幕分享。
     * @memberof TrtcCloud
     * @example
     * import { TRTCVideoResolution, TRTCVideoResolutionMode, TRTCVideoStreamType} from '@/TrtcCloud/lib/TrtcDefines';
     * const encParams = {
     *   videoResolution: TRTCVideoResolution.TRTCVideoResolution_640_360,
     *   videoResolutionMode: TRTCVideoResolutionMode.TRTCVideoResolutionModePortrait,
     *   videoFps: 15,
     *   videoBitrate: 900,
     *   minVideoBitrate: 200,
     *   enableAdjustRes: false,
     * };
     * const shareParams = {
     *   enableForegroundService: true,
     *   appGroup: 'xxx',
     * };
     * this.trtcCloud.startScreenCapture(TRTCVideoStreamType.TRTCVideoStreamTypeSub, encParams, shareParams);
     */
    startScreenCapture(streamType = TRTCVideoStreamType.TRTCVideoStreamTypeSub, encParams = null, shareParams = {}) {
      return TrtcCloudImpl._getInstance().startScreenCapture(streamType, encParams, shareParams);
    }
    /**
     * 停止屏幕分享
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.stopScreenCapture();
     */
    stopScreenCapture() {
      return TrtcCloudImpl._getInstance().stopScreenCapture();
    }
    /**
     * 暂停屏幕分享
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.pauseScreenCapture();
     */
    pauseScreenCapture() {
      return TrtcCloudImpl._getInstance().pauseScreenCapture();
    }
    /**
     * 恢复屏幕分享
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.resumeScreenCapture();
     */
    resumeScreenCapture() {
      return TrtcCloudImpl._getInstance().resumeScreenCapture();
    }
    /**
     * 设置系统音量类型（仅适用于移动设备）
     *
     * @param {TXSystemVolumeType} type 系统音量类型
     *
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.setSystemVolumeType(TXSystemVolumeType.TXSystemVolumeTypeAuto)
     */
    setSystemVolumeType(type) {
      return TrtcCloudImpl._getInstance().setSystemVolumeType(type);
    }
    /**
    * 设置本地画面被暂停期间的替代图片
    *
    * 当您调用 muteLocaLVideo（true）暂停本地画面时，您可以通过调用本接口设置一张替代图片，设置后，房间中的其他用户会看到这张替代图片，而不是黑屏画面。
    *
    * @param {Number} fps 设置替代图片帧率，最小值为5，最大值为10，默认5。
    * @param {String} image 设置替代图片，空值代表在 muteLocalVideo 之后不再发送视频流数据，默认值为空。
    * @memberof TrtcCloud
    * @example
    * this.trtcCloud.setVideoMuteImage(6, 'xxxx');
    */
    setVideoMuteImage(fps, image) {
      return TrtcCloudImpl._getInstance().setVideoMuteImage(fps, image);
    }
    /**
      * 开启大小画面双路编码模式
      *
      * 开启双路编码模式后，当前用户的编码器会同时输出【高清大画面】和【低清小画面】两路视频流（但只有一路音频流）。
      * 如此以来，房间中的其他用户就可以根据自身的网络情况或屏幕大小选择订阅【高清大画面】或是【低清小画面】。
    
      * @param {Boolean} enable 是否开启小画面编码，默认值：false。
      * @param {TRTCVideoEncParam} smallVideoEncParam 小流的视频参数。
      *
      * @memberof TrtcCloud
      * @example
      * import { TRTCVideoEncParam, TRTCVideoResolution, TRTCVideoResolutionMode } from '@/TrtcCloud/lib/TrtcDefines';
      * this.trtcCloud.enableEncSmallVideoStream(true, {videoResolution: TRTCVideoResolution.TRTCVideoResolution_120_120, videoResolutionMode: TRTCVideoResolutionMode.TRTCVideoResolutionModeLandscape})
      */
    enableEncSmallVideoStream(enable, smallVideoEncParam) {
      return TrtcCloudImpl._getInstance().enableEncSmallVideoStream(enable, smallVideoEncParam);
    }
    /////////////////////////////////////////////////////////////////////////////////
    //
    //                      美颜 + 水印
    //
    /////////////////////////////////////////////////////////////////////////////////
    /**
     * 设置美颜（磨皮）算法
     * TRTC 内置多种不同的磨皮算法，您可以选择最适合您产品定位的方案
     *
     * **Note:**
     * - 设置美颜前，先调用 `setBeautyLevel` 设置美颜级别。否则美颜级别为 0 表示关闭美颜
     *
     * @param {TRTCBeautyStyle} beautyStyle 美颜风格，TRTCBeautyStyleSmooth：光滑；TRTCBeautyStyleNature：自然；TRTCBeautyStylePitu：优图
     * @memberof TrtcCloud
     * @example
     * import { TRTCBeautyStyle } from '@/TrtcCloud/lib/TrtcDefines';
     * const beautyLevel = 5; // 美颜级别，取值范围0 - 9； 0表示关闭，9表示效果最明显。
     * this.trtcCloud.setBeautyLevel(beautyLevel);
     * this.trtcCloud.setBeautyStyle(TRTCBeautyStyle.TRTCBeautyStyleSmooth);
     */
    setBeautyStyle(beautyStyle) {
      return TrtcCloudImpl._getInstance().setBeautyStyle(beautyStyle);
    }
    /**
     * 设置美颜级别
     * @param {Number} beautyLevel	美颜级别，取值范围0 - 9； 0表示关闭，9表示效果最明显。
     *
     * @memberof TrtcCloud
     * @example
     * const beautyLevel = 5; // 美颜级别，取值范围0 - 9； 0表示关闭，9表示效果最明显。
     * this.trtcCloud.setBeautyLevel(beautyLevel);
     */
    setBeautyLevel(beautyLevel) {
      return TrtcCloudImpl._getInstance().setBeautyLevel(beautyLevel);
    }
    /////////////////////////////////////////////////////////////////////////////////
    //
    //                      背景音效
    //
    /////////////////////////////////////////////////////////////////////////////////
    /**
     * 开始播放背景音乐
     * 每个音乐都需要您指定具体的 ID，您可以通过该 ID 对音乐的开始、停止、音量等进行设置。<br>
     * **Note:**
     * - 如果要多次播放同一首背景音乐，请不要每次播放都分配一个新的 ID，我们推荐使用相同的 ID。
     * - 若您希望同时播放多首不同的音乐，请为不同的音乐分配不同的 ID 进行播放。
     * - 如果使用同一个 ID 播放不同音乐，SDK 会先停止播放旧的音乐，再播放新的音乐。
     *
     * **Note:**<br>
     * 在 uni-app 中 path 如何获取。
     * - 使用 cdn 地址，例如：`path = https://web.sdk.qcloud.com/component/TUIKit/assets/uni-app/calling-bell-1.mp3;`
     * - 使用本地绝对路径。
     *     1. 通过 [uni.saveFile](https://zh.uniapp.dcloud.io/api/file/file.html#savefile) 获取保存后的相对路径（建议这种路径）。
     *     2. 将上一步的相对路径转成绝对路径，[plus.io.convertLocalFileSystemURL](https://www.html5plus.org/doc/zh_cn/io.html#plus.io.convertLocalFileSystemURL)。
     *
     * @param {AudioMusicParam} musicParam 音乐参数
     * @param {Number} musicParam.id 音乐 ID
     * @param {String} musicParam.path 音效文件的完整路径或 URL 地址。支持的音频格式包括 MP3、AAC、M4A、WAV
     * @param {Number} musicParam.loopCount 音乐循环播放的次数。取值范围为0 - 任意正整数，默认值：0。0表示播放音乐一次；1表示播放音乐两次；以此类推
     * @param {Boolean} musicParam.publish 是否将音乐传到远端。true：音乐在本地播放的同时，远端用户也能听到该音乐；false：主播只能在本地听到该音乐，远端观众听不到。默认值：false。
     * @param {Boolean} musicParam.isShortFile 播放的是否为短音乐文件。true：需要重复播放的短音乐文件；false：正常的音乐文件。默认值：false
     * @param {Number} musicParam.startTimeMS 音乐开始播放时间点，单位: 毫秒。
     * @param {Number} musicParam.endTimeMS 音乐结束播放时间点，单位: 毫秒，0 表示播放至文件结尾。
     * @memberof TrtcCloud
     * @example
     * import { AudioMusicParam } from '@/TrtcCloud/lib/TrtcDefines';
     * const musicParam = {
     *  id: 1,
     *  path: '',
     *  loopCount: 1,
     *  publish: true,
     *  isShortFile: false,
     *  startTimeMS: 0,
     *  endTimeMS: 0,
     * };
     * this.trtcCloud.startPlayMusic(musicParam);
     */
    startPlayMusic(musicParam) {
      return TrtcCloudImpl._getInstance().startPlayMusic(musicParam);
    }
    /**
     * 停止播放背景音乐
     * @param {Number} id	音乐 ID
     *
     * @memberof TrtcCloud
     * @example
     * const musicId = 5;
     * this.trtcCloud.stopPlayMusic(musicId);
     */
    stopPlayMusic(id) {
      return TrtcCloudImpl._getInstance().stopPlayMusic(id);
    }
    /**
     * 暂停播放背景音乐
     * @param {Number} id	音乐 ID
     * @memberof TrtcCloud
     * @example
     * const musicId = 5;
     * this.trtcCloud.pausePlayMusic(musicId);
     */
    pausePlayMusic(id) {
      return TrtcCloudImpl._getInstance().pausePlayMusic(id);
    }
    /**
     * 恢复播放背景音乐
     * @param {Number} id	音乐 ID
     * @memberof TrtcCloud
     * @example
     * const musicId = 5;
     * this.trtcCloud.resumePlayMusic(musicId);
     */
    resumePlayMusic(id) {
      return TrtcCloudImpl._getInstance().resumePlayMusic(id);
    }
    /**
     * 调用实验性接口
     * @param {any} params 实验性接口参数
     * @memberof TrtcCloud
     * @example
     * this.trtcCloud.callExperimentalAPI(params);
     */
    callExperimentalAPI(params) {
      return TrtcCloudImpl._getInstance().callExperimentalAPI(params);
    }
    /**
       * 使用 UDP 通道发送自定义消息给房间内所有用户<br>
       * 该接口可以让您借助 TRTC 的 UDP 通道，向当前房间里的其他用户广播自定义数据，以达到传输信令的目的。
       * 房间中的其他用户可以通过 onRecvCustomCmdMsg 事件接收消息。
       *
       * **Note:**
       * 1. 发送消息到房间内所有用户（暂时不支持 Web/小程序端），每秒最多能发送30条消息（与 {sendSEIMsg} 共享限制）。
       * 2. 每个包最大为 1KB，超过则很有可能会被中间路由器或者服务器丢弃。
       * 3. 每个客户端每秒最多能发送总计 16KB 数据（与 {sendSEIMsg} 共享限制）。
       * 4. 请将 `reliable` 和 `ordered` 同时设置为 true 或同时设置为 false，暂不支持交叉设置。
       * 5. 强烈建议您将不同类型的消息设定为不同的 cmdID，这样可以在要求有序的情况下减小消息时延。
       *
       * @param {any} params - 参数
       * @param {Number} params.cmdID     - 消息 ID，取值范围为 [1, 10]
       * @param {String} params.data      - 待发送的消息，单个消息的最大长度被限制为 1KB
       * @param {Boolean} params.reliable - 是否可靠发送，可靠发送可以获得更高的发送成功率，但可靠发送比不可靠发送会带来更大的接收延迟
       * @param {Number} params.ordered   - 是否要求有序，即是否要求接收端的数据包顺序和发送端的数据包顺序一致（这会带来一定的接收延时）
       * @return true：消息已经发出；false：消息发送失败。
    
       * @memberof TrtcCloud
       * @example
       * const params = {
       *  cmdID: 1,
       *  data: 'hello world',
       *  reliable: true,
       *  ordered: true,
       * };
       * this.trtcCloud.sendCustomCmdMsg(params);
       */
    sendCustomCmdMsg(params) {
      return TrtcCloudImpl._getInstance().sendCustomCmdMsg(params);
    }
    /////////////////////////////////////////////////////////////////////////////////
    //
    //                       设置 TRTCCallback 回调
    //
    /////////////////////////////////////////////////////////////////////////////////
    /**
     * 设置 TrtcCloud 回调
     *
     * @example
     * // 创建/使用/销毁 TrtcCloud 对象的示例代码：
     * import TrtcCloud from '@/TrtcCloud/lib/index';
     * this.trtcCloud = new TrtcCloud();
     *
     * // 添加事件监听的方法，事件关键字详见下方”通用事件回调“
     * this.trtcCloud.on('onEnterRoom', (result) => {
     *   if (result > 0) {
     *     __f__('log','at TrtcCloud/lib/index.js:805',`enter room success, spend ${result}ms`);
     *   } else {
     *     __f__('log','at TrtcCloud/lib/index.js:807',`enter room failed, error code = ${result}`);
     *   }
     * });
     *
     * @namespace TRTCCallback
     */
    /////////////////////////////////////////////////////////////////////////////////
    //
    //                      （一）事件回调
    //
    /////////////////////////////////////////////////////////////////////////////////
    /**
     * 错误回调，表示 SDK 不可恢复的错误，一定要监听并分情况给用户适当的界面提示<br>
     * @event TRTCCallback#onError
     * @param {Number} code 错误码，[详见](https://cloud.tencent.com/document/product/647/38308#.E9.94.99.E8.AF.AF.E7.A0.81.E8.A1.A8)
     * @param {String} message 错误信息
     * @param {Object} extraInfo 扩展信息字段，个别错误码可能会带额外的信息帮助定位问题
     */
    onError(code, message, extraInfo) {
    }
    /**
     * 警告回调，用于告知您一些非严重性问题，例如出现卡顿或者可恢复的解码失败<br>
     * @event TRTCCallback#onWarning
     * @param {Number} code 警告码，[详见](https://cloud.tencent.com/document/product/647/38308#.E8.AD.A6.E5.91.8A.E7.A0.81.E8.A1.A8)
     * @param {String} message 警告信息
     * @param {Object} extraInfo 扩展信息字段，个别警告码可能会带额外的信息帮助定位问题
     */
    onWarning(code, message, extraInfo) {
    }
    /**
     * 进房后的回调<br>
     * 调用 `enterRoom()` 接口执行进房操作后，会收到 `onEnterRoom(result)` 回调<br>
     * 如果加入成功，result 会是一个正数（result > 0），代表加入房间的时间消耗，单位是毫秒（ms）。<br>
     * 如果加入失败，result 会是一个负数（result < 0），代表进房失败的错误码。
     *
     * @event TRTCCallback#onEnterRoom
     * @param {Number} result 进房耗时
     */
    onEnterRoom(result) {
    }
    /**
     * 离开房间的事件回调<br>
     * 调用 `exitRoom()` 接口会执行退出房间的相关逻辑，例如释放音视频设备资源和编解码器资源等。待资源释放完毕，会通过 `onExitRoom()` 回调通知到您<br>
     *
     * **Note:**
     * - 如果您要再次调用 `enterRoom()` 或者切换到其他的音视频 SDK，请等待 `onExitRoom()` 回调到来之后再执行相关操作。 否则可能会遇到音频设备被占用等各种异常问题
     *
     * @event TRTCCallback#onExitRoom
     * @param {Number} reason 离开房间原因，0：主动调用 exitRoom 退房；1：被服务器踢出当前房间；2：当前房间整个被解散
     */
    onExitRoom(reason) {
    }
    /**
     * 跨房通话事件回调<br>
     * 调用 TRTCCloud 中的 [connectOtherRoom()](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TrtcCloud.html#connectOtherRoom) 接口会将两个不同房间中的主播拉通视频通话，也就是所谓的“主播PK”功能。
     * 调用者会收到 onConnectOtherRoom() 事件回调来获知跨房通话是否成功， 如果成功，两个房间中的所有用户都会收到来自另一个房间中的 PK 主播的 [onUserVideoAvailable()](http://127.0.0.1:5500/UniApp-TRTC-SDK/packages/TrtcCloud/docs/zh-cn/api/TRTCCallback.html#event:onUserVideoAvailable) 回调。
     *
     * @event TRTCCallback#onConnectOtherRoom
     * @param {Object} params 调用 [connectOtherRoom()](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TrtcCloud.html#connectOtherRoom) 接口返回值数据。
     * - userId：跨房通话时对端 userId
     * - errCode: [错误状态码](https://cloud.tencent.com/document/product/647/38308#.E8.AD.A6.E5.91.8A.E7.A0.81.E8.A1.A8),返回0表示跨房通话成功。
     * - errMsg: 状态信息，跨房通话成功返回 OK。
     */
    onConnectOtherRoom(params) {
    }
    /**
     * 结束跨房通话的结果回调<br>
     * 调用 TRTCCloud 中的 [disconnectOtherRoom()](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TrtcCloud.html#disconnectOtherRoom) 接口会将两个不同房间中的主播拉通视频通话，也就是所谓的“主播PK”功能。
     * 调用者会收到 onDisconnectOtherRoom() 事件回调来获知结束跨房通话是否成功。
     *
     * @event TRTCCallback#onDisconnectOtherRoom
     * @param {Object} params 调用 [disconnectOtherRoom()](https://web.sdk.qcloud.com/trtc/uniapp/doc/zh-cn/TrtcCloud.html#disconnectOtherRoom) 失败时返回的错误数据。
     * - errCode: [错误状态码](https://cloud.tencent.com/document/product/647/38308#.E8.AD.A6.E5.91.8A.E7.A0.81.E8.A1.A8)。
     * - errMsg: 错误信息。
     */
    onDisconnectOtherRoom(params) {
    }
    /**
     * 切换角色的事件回调<br>
     * 调用 TRTCCloud 中的 switchRole() 接口会切换主播和观众的角色，该操作会伴随一个线路切换的过程， 待 SDK 切换完成后，会抛出 onSwitchRole() 事件回调
     *
     * @event TRTCCallback#onSwitchRole
     * @param {Number} code 错误码，[详见](https://cloud.tencent.com/document/product/647/38308#.E8.AD.A6.E5.91.8A.E7.A0.81.E8.A1.A8)
     * @param {String} message 错误信息
     */
    onSwitchRole(code, message) {
    }
    /**
     * 开始渲染本地或远程用户的首帧画面<br>
     * 如果 userId 为 null，代表开始渲染本地采集的摄像头画面，需要您先调用 `startLocalPreview` 触发。 如果 userId 不为 null，代表开始渲染远程用户的首帧画面，需要您先调用 `startRemoteView` 触发<br>
     * 只有当您调用 `startLocalPreview()、startRemoteView() 或 startRemoteSubStreamView()` 之后，才会触发该回调
     *
     * @event TRTCCallback#onFirstVideoFrame
     * @param {String} userId 本地或远程用户 ID，如果 userId === null 代表本地，userId !== null 代表远程
     * @param {Number} streamType 视频流类型：摄像头或屏幕分享
     * @param {Number} width 画面宽度
     * @param {Number} height 画面高度
     */
    onFirstVideoFrame(userId, streamType, width, height) {
    }
    /**
     * 开始播放远程用户的首帧音频（本地声音暂不通知）<br>
     * 如果 userId 为 null，代表开始渲染本地采集的摄像头画面，需要您先调用 `startLocalPreview` 触发。 如果 userId 不为 null，代表开始渲染远程用户的首帧画面，需要您先调用 `startRemoteView` 触发<br>
     * 只有当您调用 `startLocalPreview()、startRemoteView() 或 startRemoteSubStreamView()` 之后，才会触发该回调
     *
     * @event TRTCCallback#onFirstAudioFrame
     * @param {String} userId 远程用户 ID
     */
    onFirstAudioFrame(userId) {
    }
    /**
     * 截图完成时回调<br>
     * @event TRTCCallback#onSnapshotComplete
     * @param {String} base64Data 截图对应的 base64 数据
     * @param {String} message 错误信息
     */
    onSnapshotComplete(base64Data, message) {
    }
    /**
     * 麦克风准备就绪
     */
    onMicDidReady() {
    }
    /**
     * 摄像头准备就绪
     */
    onCameraDidReady() {
    }
    /**
     * 网络质量：该回调每2秒触发一次，统计当前网络的上行和下行质量<br>
     * userId 为本地用户 ID 代表自己当前的视频质量
     *
     * @param {String} localQuality 上行网络质量
     * @param {String} remoteQuality 下行网络质量
     */
    onNetworkQuality(localQuality, remoteList) {
    }
    /**
     * 有用户加入当前房间<br>
     * 出于性能方面的考虑，在两种不同的应用场景下，该通知的行为会有差别：<br>
     * 通话场景（TRTCAppScene.TRTCAppSceneVideoCall 和 TRTCAppScene.TRTCAppSceneAudioCall）：该场景下用户没有角色的区别，任何用户进入房间都会触发该通知。<br>
     * 直播场景（TRTCAppScene.TRTCAppSceneLIVE 和 TRTCAppScene.TRTCAppSceneVoiceChatRoom ）：该场景不限制观众的数量，如果任何用户进出都抛出回调会引起很大的性能损耗，所以该场景下只有主播进入房间时才会触发该通知，观众进入房间不会触发该通知
     *
     * @event TRTCCallback#onRemoteUserEnterRoom
     * @param {String} userId 用户标识 ID
     */
    onRemoteUserEnterRoom(userId) {
    }
    /**
     * 有用户离开当前房间<br>
     * 与 onRemoteUserEnterRoom 相对应，在两种不同的应用场景下，该通知的行为会有差别：<br>
     * 通话场景（TRTCAppScene.TRTCAppSceneVideoCall 和 TRTCAppScene.TRTCAppSceneAudioCall）：该场景下用户没有角色的区别，任何用户进入房间都会触发该通知。<br>
     * 直播场景（TRTCAppScene.TRTCAppSceneLIVE 和 TRTCAppScene.TRTCAppSceneVoiceChatRoom ）：该场景不限制观众的数量，如果任何用户进出都抛出回调会引起很大的性能损耗，所以该场景下只有主播进入房间时才会触发该通知，观众进入房间不会触发该通知
     *
     * @event TRTCCallback#onRemoteUserLeaveRoom
     * @param {String} userId 用户标识 ID
     * @param {Number} reason 离开原因，0 表示用户主动退出房间，1 表示用户超时退出，2 表示被踢出房间
     */
    onRemoteUserLeaveRoom(userId, reason) {
    }
    /**
     * 首帧本地音频数据已经被送出<br>
     * 在 `enterRoom()` 并 `startLocalAudio()` 成功后开始麦克风采集，并将采集到的声音进行编码。 当 SDK 成功向云端送出第一帧音频数据后，会抛出这个回调事件
     *
     * @event TRTCCallback#onSendFirstLocalAudioFrame
     */
    onSendFirstLocalAudioFrame() {
    }
    /**
     * 首帧本地视频数据已经被送出<br>
     * SDK 会在 `enterRoom()` 并 `startLocalPreview()` 成功后开始摄像头采集，并将采集到的画面进行编码。 当 SDK 成功向云端送出第一帧视频数据后，会抛出这个回调事件
     *
     * @event TRTCCallback#onSendFirstLocalVideoFrame
     * @param {Number} streamType 视频流类型，大画面、小画面或辅流画面（屏幕分享）
     */
    onSendFirstLocalVideoFrame(streamType) {
    }
    /**
     * 技术指标统计回调<br>
     * 如果您是熟悉音视频领域相关术语，可以通过这个回调获取 SDK 的所有技术指标。 如果您是首次开发音视频相关项目，可以只关注 `onNetworkQuality` 回调
     *
     * **Note:**
     * - 每 2 秒回调一次
     *
     * @param {Object} statics 状态数据
     */
    onStatistics(statics) {
    }
    /**
     * 远端用户是否存在可播放的音频数据<br>
     * @event TRTCCallback#onUserAudioAvailable
     * @param {String} userId 用户标识 ID
     * @param {Boolean} available 声音是否开启
     */
    onUserAudioAvailable(userId, available) {
    }
    /**
     * 远端用户是否存在可播放的主路画面（一般用于摄像头）<br>
     * 当您收到 `onUserVideoAvailable(userId, true)` 通知时，表示该路画面已经有可用的视频数据帧到达。 此时，您需要调用 `startRemoteView(userId)` 接口加载该用户的远程画面。 然后，您会收到名为 onFirstVideoFrame(userid) 的首帧画面渲染回调。<br>
     * 当您收到 `onUserVideoAvailable(userId, false)` 通知时，表示该路远程画面已经被关闭，可能由于该用户调用了 `muteLocalVideo()` 或 `stopLocalPreview()`。
     *
     * @event TRTCCallback#onUserVideoAvailable
     * @param {String} userId 用户标识 ID
     * @param {Boolean} available 画面是否开启
     */
    onUserVideoAvailable(userId, available) {
    }
    /**
     * 用于提示音量大小的回调，包括每个 userId 的音量和远端总音量<br>
     * SDK 可以评估每一路音频的音量大小，并每隔一段时间抛出该事件回调，您可以根据音量大小在 UI 上做出相应的提示，比如“波形图”或“音量槽”。 要完成这个功能， 您需要先调用 enableAudioVolumeEvaluation 开启这个能力并设定事件抛出的时间间隔。 需要补充说明的是，无论当前房间中是否有人说话，SDK 都会按照您设定的时间间隔定时抛出此事件回调，只不过当没有人说话时，userVolumes 为空，totalVolume 为 0。
     *
     * **Note:**
     * - userVolumes 为一个数组，对于数组中的每一个元素，当 userId 为空时表示本地麦克风采集的音量大小，当 userId 不为空时代表远端用户的音量大小
     *
     * @event TRTCCallback#onUserVoiceVolume
     * @param {Array} userVolumes 是一个数组，用于承载所有正在说话的用户的音量大小，取值范围 0 - 100
     * @param {Number} totalVolume 所有远端用户的总音量大小, 取值范围 0 - 100
     */
    onUserVoiceVolume(userVolumes, totalVolume) {
    }
    /**
     * 屏幕分享开启的事件回调<br>
     * 当您通过 startScreenCapture 等相关接口启动屏幕分享时，SDK 便会抛出此事件回调
     * @event TRTCCallback#onScreenCaptureStarted
     */
    onScreenCaptureStarted() {
    }
    /**
     * 屏幕分享停止的事件回调<br>
     * 当您通过 stopScreenCapture 停止屏幕分享时，SDK 便会抛出此事件回调
     * @event TRTCCallback#onScreenCaptureStopped
     * @param {Number} reason 停止原因，0：用户主动停止；1：屏幕窗口关闭导致停止；2：表示屏幕分享的显示屏状态变更（如接口被拔出、投影模式变更等）
     */
    onScreenCaptureStopped(reason) {
    }
    /**
     * 屏幕分享停止的事件回调<br>
     * 当您通过 pauseScreenCapture 停止屏幕分享时，SDK 便会抛出此事件回调
     * @event TRTCCallback#onScreenCapturePaused
     * @param {Number} reason 停止原因，0：用户主动停止；1：屏幕窗口关闭导致停止；2：表示屏幕分享的显示屏状态变更（如接口被拔出、投影模式变更等）
     */
    onScreenCapturePaused(reason) {
    }
    /**
     * 屏幕分享恢复的事件回调<br>
     * 当您通过 resumeScreenCapture 恢复屏幕分享时，SDK 便会抛出此事件回调
     * @event TRTCCallback#onScreenCaptureResumed
     */
    onScreenCaptureResumed() {
    }
    /**
     * 某远端用户发布/取消了辅路视频画面<br>
     * “辅路画面”一般被用于承载屏幕分享的画面。当您收到 onUserSubStreamAvailable(userId, true) 通知时，表示该路画面已经有可播放的视频帧到达。 此时，您需要调用 startRemoteView 接口订阅该用户的远程画面，订阅成功后，您会继续收到该用户的首帧画面渲染回调 onFirstVideoFrame(userId)
     *
     * **Note:**
     * - 拉取 Web 端（用 [WebRTC](https://web.sdk.qcloud.com/trtc/webrtc/doc/zh-cn/index.html) 实现屏幕分享）的屏幕分享，收不到 onUserSubStreamAvailable 事件。因为 [WebRTC](https://web.sdk.qcloud.com/trtc/webrtc/doc/zh-cn/index.html) 推的屏幕分享也是主流
     * @param {String} userId 用户 ID
     * @param {Boolean} available 是否可用，true 表示辅流可用
     * @event TRTCCallback#onUserSubStreamAvailable
     */
    onUserSubStreamAvailable(userId, available) {
    }
    /**
     * 用户视频大小发生改变回调。<br>
     * 当您收到 onUserVideoSizeChanged(userId, streamtype, newWidth, newHeight) 通知时，表示该路画面大小发生了调整，调整的原因可能是该用户调用了 setVideoEncoderParam 或者 setSubStreamEncoderParam 重新设置了画面尺寸。
     * @param {String} userId 用户 ID
     * @param {Number} streamType 视频流类型，仅支持 TRTCVideoStreamTypeBig 和 TRTCVideoStreamTypeSub
     * @param {Number} newWidth 视频流的宽度（像素）
     * @param {Number} newHeight 视频流的高度（像素）
     * @event TRTCCallback#onUserVideoSizeChanged
     */
    onUserVideoSizeChanged(userId, streamType, newWidth, newHeight) {
    }
    /**
     * 背景音乐开始播放
     * @param {Number} id 播放的 id
     * @param {Number} errCode 播放的状态码
     * @event TRTCCallback#onStart
     */
    onStart(id, errCode) {
    }
    /**
     * 背景音乐的播放进度
     * @param {Number} id 播放的 id
     * @param {Number} curPtsMS 当前播放的位置
     * @param {Number} durationMS 当前音频总时长
     * @event TRTCCallback#onPlayProgress
     */
    onPlayProgress(id, curPtsMS, durationMS) {
    }
    /**
     * 背景音乐已经播放完毕
     * @param {Number} id 播放的 id
     * @param {Number} errCode 播放结束的状态码
     * @event TRTCCallback#onComplete
     */
    onComplete(id, errCode) {
    }
    /**
      * 收到自定义消息的事件回调。
      *
      * 当房间中的某个用户使用 {sendCustomCmdMsg} 发送自定义 UDP 消息时，房间中的其他用户可以通过 `onRecvCustomCmdMsg` 事件回调接收到该条消息。
      * @param {String} userId 用户标识。
      * @param {Number} cmdID 命令 ID。
      * @param {Number} seq   消息序号。
      * @param {String} message 消息数据。
      * @event TRTCCallback#onRecvCustomCmdMsg
      */
    onRecvCustomCmdMsg(userId, cmdID, seq, message) {
    }
  }
  var isIos;
  isIos = plus.os.name == "iOS";
  function judgeIosPermissionPush() {
    var result = false;
    var UIApplication = plus.ios.import("UIApplication");
    var app = UIApplication.sharedApplication();
    var enabledTypes = 0;
    if (app.currentUserNotificationSettings) {
      var settings = app.currentUserNotificationSettings();
      enabledTypes = settings.plusGetAttribute("types");
      formatAppLog("log", "at TrtcCloud/permission.js:18", "enabledTypes1:" + enabledTypes);
      if (enabledTypes == 0) {
        formatAppLog("log", "at TrtcCloud/permission.js:20", "推送权限没有开启");
      } else {
        result = true;
        formatAppLog("log", "at TrtcCloud/permission.js:23", "已经开启推送功能!");
      }
      plus.ios.deleteObject(settings);
    } else {
      enabledTypes = app.enabledRemoteNotificationTypes();
      if (enabledTypes == 0) {
        formatAppLog("log", "at TrtcCloud/permission.js:29", "推送权限没有开启!");
      } else {
        result = true;
        formatAppLog("log", "at TrtcCloud/permission.js:32", "已经开启推送功能!");
      }
      formatAppLog("log", "at TrtcCloud/permission.js:34", "enabledTypes2:" + enabledTypes);
    }
    plus.ios.deleteObject(app);
    plus.ios.deleteObject(UIApplication);
    return result;
  }
  function judgeIosPermissionLocation() {
    var result = false;
    var cllocationManger = plus.ios.import("CLLocationManager");
    var status = cllocationManger.authorizationStatus();
    result = status != 2;
    formatAppLog("log", "at TrtcCloud/permission.js:47", "定位权限开启：" + result);
    plus.ios.deleteObject(cllocationManger);
    return result;
  }
  function judgeIosPermissionRecord() {
    var result = false;
    var avaudiosession = plus.ios.import("AVAudioSession");
    var avaudio = avaudiosession.sharedInstance();
    var permissionStatus = avaudio.recordPermission();
    formatAppLog("log", "at TrtcCloud/permission.js:68", "permissionStatus:" + permissionStatus);
    if (permissionStatus == 1684369017 || permissionStatus == 1970168948) {
      formatAppLog("log", "at TrtcCloud/permission.js:70", "麦克风权限没有开启");
    } else {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:73", "麦克风权限已经开启");
    }
    plus.ios.deleteObject(avaudiosession);
    return result;
  }
  function judgeIosPermissionCamera() {
    var result = false;
    var AVCaptureDevice = plus.ios.import("AVCaptureDevice");
    var authStatus = AVCaptureDevice.authorizationStatusForMediaType("vide");
    formatAppLog("log", "at TrtcCloud/permission.js:84", "authStatus:" + authStatus);
    if (authStatus == 3) {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:87", "相机权限已经开启");
    } else {
      formatAppLog("log", "at TrtcCloud/permission.js:89", "相机权限没有开启");
    }
    plus.ios.deleteObject(AVCaptureDevice);
    return result;
  }
  function judgeIosPermissionPhotoLibrary() {
    var result = false;
    var PHPhotoLibrary = plus.ios.import("PHPhotoLibrary");
    var authStatus = PHPhotoLibrary.authorizationStatus();
    formatAppLog("log", "at TrtcCloud/permission.js:100", "authStatus:" + authStatus);
    if (authStatus == 3) {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:103", "相册权限已经开启");
    } else {
      formatAppLog("log", "at TrtcCloud/permission.js:105", "相册权限没有开启");
    }
    plus.ios.deleteObject(PHPhotoLibrary);
    return result;
  }
  function judgeIosPermissionContact() {
    var result = false;
    var CNContactStore = plus.ios.import("CNContactStore");
    var cnAuthStatus = CNContactStore.authorizationStatusForEntityType(0);
    if (cnAuthStatus == 3) {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:118", "通讯录权限已经开启");
    } else {
      formatAppLog("log", "at TrtcCloud/permission.js:120", "通讯录权限没有开启");
    }
    plus.ios.deleteObject(CNContactStore);
    return result;
  }
  function judgeIosPermissionCalendar() {
    var result = false;
    var EKEventStore = plus.ios.import("EKEventStore");
    var ekAuthStatus = EKEventStore.authorizationStatusForEntityType(0);
    if (ekAuthStatus == 3) {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:133", "日历权限已经开启");
    } else {
      formatAppLog("log", "at TrtcCloud/permission.js:135", "日历权限没有开启");
    }
    plus.ios.deleteObject(EKEventStore);
    return result;
  }
  function judgeIosPermissionMemo() {
    var result = false;
    var EKEventStore = plus.ios.import("EKEventStore");
    var ekAuthStatus = EKEventStore.authorizationStatusForEntityType(1);
    if (ekAuthStatus == 3) {
      result = true;
      formatAppLog("log", "at TrtcCloud/permission.js:148", "备忘录权限已经开启");
    } else {
      formatAppLog("log", "at TrtcCloud/permission.js:150", "备忘录权限没有开启");
    }
    plus.ios.deleteObject(EKEventStore);
    return result;
  }
  function requestAndroidPermission(permissionID) {
    return new Promise((resolve, reject) => {
      plus.android.requestPermissions(
        [permissionID],
        // 理论上支持多个权限同时查询，但实际上本函数封装只处理了一个权限的情况。有需要的可自行扩展封装
        function(resultObj) {
          var result = 0;
          for (var i = 0; i < resultObj.granted.length; i++) {
            var grantedPermission = resultObj.granted[i];
            formatAppLog("log", "at TrtcCloud/permission.js:165", "已获取的权限：" + grantedPermission);
            result = 1;
          }
          for (var i = 0; i < resultObj.deniedPresent.length; i++) {
            var deniedPresentPermission = resultObj.deniedPresent[i];
            formatAppLog("log", "at TrtcCloud/permission.js:170", "拒绝本次申请的权限：" + deniedPresentPermission);
            result = 0;
          }
          for (var i = 0; i < resultObj.deniedAlways.length; i++) {
            var deniedAlwaysPermission = resultObj.deniedAlways[i];
            formatAppLog("log", "at TrtcCloud/permission.js:175", "永久拒绝申请的权限：" + deniedAlwaysPermission);
            result = -1;
          }
          resolve(result);
        },
        function(error) {
          formatAppLog("log", "at TrtcCloud/permission.js:185", "申请权限错误：" + error.code + " = " + error.message);
          resolve({
            code: error.code,
            message: error.message
          });
        }
      );
    });
  }
  function judgeIosPermission(permissionID) {
    if (permissionID == "location") {
      return judgeIosPermissionLocation();
    } else if (permissionID == "camera") {
      return judgeIosPermissionCamera();
    } else if (permissionID == "photoLibrary") {
      return judgeIosPermissionPhotoLibrary();
    } else if (permissionID == "record") {
      return judgeIosPermissionRecord();
    } else if (permissionID == "push") {
      return judgeIosPermissionPush();
    } else if (permissionID == "contact") {
      return judgeIosPermissionContact();
    } else if (permissionID == "calendar") {
      return judgeIosPermissionCalendar();
    } else if (permissionID == "memo") {
      return judgeIosPermissionMemo();
    }
    return false;
  }
  function gotoAppPermissionSetting() {
    if (isIos) {
      var UIApplication = plus.ios.import("UIApplication");
      var application2 = UIApplication.sharedApplication();
      var NSURL2 = plus.ios.import("NSURL");
      var setting2 = NSURL2.URLWithString("app-settings:");
      application2.openURL(setting2);
      plus.ios.deleteObject(setting2);
      plus.ios.deleteObject(NSURL2);
      plus.ios.deleteObject(application2);
    } else {
      var Intent = plus.android.importClass("android.content.Intent");
      var Settings = plus.android.importClass("android.provider.Settings");
      var Uri = plus.android.importClass("android.net.Uri");
      var mainActivity = plus.android.runtimeMainActivity();
      var intent = new Intent();
      intent.setAction(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);
      var uri = Uri.fromParts("package", mainActivity.getPackageName(), null);
      intent.setData(uri);
      mainActivity.startActivity(intent);
    }
  }
  function checkSystemEnableLocation() {
    if (isIos) {
      var result = false;
      var cllocationManger = plus.ios.import("CLLocationManager");
      var result = cllocationManger.locationServicesEnabled();
      formatAppLog("log", "at TrtcCloud/permission.js:251", "系统定位开启:" + result);
      plus.ios.deleteObject(cllocationManger);
      return result;
    } else {
      var context = plus.android.importClass("android.content.Context");
      var locationManager = plus.android.importClass("android.location.LocationManager");
      var main = plus.android.runtimeMainActivity();
      var mainSvr = main.getSystemService(context.LOCATION_SERVICE);
      var result = mainSvr.isProviderEnabled(locationManager.GPS_PROVIDER);
      formatAppLog("log", "at TrtcCloud/permission.js:260", "系统定位开启:" + result);
      return result;
    }
  }
  const permission = {
    judgeIosPermission,
    requestAndroidPermission,
    checkSystemEnableLocation,
    gotoAppPermissionSetting
  };
  const _imports_0$2 = "/static/麦克风.png";
  const _imports_1$1 = "/static/关闭扬声器.png";
  const _imports_3$1 = "/static/照相机.png";
  const _imports_3 = "/static/挂断.png";
  const _export_sfc = (sfc, props) => {
    const target = sfc.__vccOpts || sfc;
    for (const [key, val] of props) {
      target[key] = val;
    }
    return target;
  };
  const USE_TRTC = true;
  const TRTC_BOT_USER_ID = "user_bot";
  const TRTC_AUTO_INTERRUPT_VOLUME_THRESHOLD = 15;
  const TRTC_INTERRUPT_COOLDOWN_MS = 800;
  const VAD_SILENCE_MS = 800;
  const VAD_INTERRUPT_COOLDOWN_MS = 500;
  const _sfc_main$6 = {
    __name: "AIVoiceCall",
    emits: ["close"],
    setup(__props, { expose: __expose, emit: __emit }) {
      __expose();
      const emit = __emit;
      const muted = vue.ref(false);
      const showSubtitle = vue.ref(true);
      const wsRef = { current: null };
      const audioQueue = [];
      const preloadQueue = [];
      let isPlaying = false;
      let innerAudio = null;
      let recorder = null;
      let shouldAutoRestartRecorder = true;
      let h5MediaStream = null;
      let h5MediaRecorder = null;
      let h5Chunks = [];
      let trtcCloud2 = null;
      let trtcTaskId = null;
      let trtcUserId = "";
      let trtcRoomId = "";
      let trtcSessionId = "";
      let trtcLastInterruptAt = 0;
      function sanitizeDisplayText(v, maxLen = 120) {
        if (v === null || v === void 0)
          return "";
        if (typeof v !== "string")
          return "";
        let s = v.trim();
        if (!s)
          return "";
        if (s.startsWith("{") && s.includes('"type"') || s.startsWith("[") && s.includes('"type"'))
          return "";
        s = s.replace(/[\r\n\t]+/g, " ").replace(/\s{2,}/g, " ");
        if (s.length > maxLen)
          s = s.slice(0, maxLen) + "…";
        return s;
      }
      async function ensureMicPermission() {
        try {
          const sys = uni.getSystemInfoSync();
          if ((sys == null ? void 0 : sys.platform) === "android") {
            const r = await permission.requestAndroidPermission("android.permission.RECORD_AUDIO");
            if (r === 1)
              return true;
            if (r === -1) {
              uni.showModal({
                title: "需要麦克风权限",
                content: "请在系统设置中开启麦克风权限后再使用语音通话。",
                success: (res) => {
                  if (res.confirm) {
                    try {
                      permission.gotoAppPermissionSetting();
                    } catch (e) {
                    }
                  }
                }
              });
            }
            return false;
          }
          const ok = permission.judgeIosPermission("record");
          if (!ok) {
            uni.showModal({
              title: "需要麦克风权限",
              content: "请在系统设置中开启麦克风权限后再使用语音通话。",
              success: (res) => {
                if (res.confirm) {
                  try {
                    permission.gotoAppPermissionSetting();
                  } catch (e) {
                  }
                }
              }
            });
          }
          return !!ok;
        } catch (e) {
          return false;
        }
      }
      async function sendAudioBase64InChunks(base64, chunkChars = 16 * 1024) {
        if (!base64 || !wsRef.current)
          return;
        const safeChunkChars = Math.max(1024, chunkChars - chunkChars % 4);
        let offset = 0;
        let seq = 0;
        chatStore.setVoiceCallStatus("thinking");
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:179", "[audio] sending base64 len:", base64.length, "chunkChars:", safeChunkChars);
        while (wsRef.current && offset < base64.length) {
          let end = Math.min(base64.length, offset + safeChunkChars);
          end = end - (end - offset) % 4;
          if (end <= offset)
            end = Math.min(base64.length, offset + 4);
          const part = base64.slice(offset, end);
          offset = end;
          seq += 1;
          const ok = await wsRef.current.send({ type: "audio", data: part, seq });
          if (!ok) {
            formatAppLog("error", "at pages/voice/AIVoiceCall.vue:192", "[audio] chunk send failed at seq:", seq);
            uni.showToast({ title: "音频发送失败，请重试", icon: "none" });
            return;
          }
          await new Promise((r) => setTimeout(r, 5));
        }
        if (!wsRef.current)
          return;
        const okEnd = await wsRef.current.send({ type: "speech_end" });
        if (!okEnd) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:203", "[audio] speech_end send failed");
          uni.showToast({ title: "发送结束失败，请重试", icon: "none" });
        }
      }
      let vadIsSpeaking = false;
      let vadHasSpeechInSegment = false;
      let vadLastSpeakAt = 0;
      let vadNoiseFloor = 0;
      let vadNoiseSamples = 0;
      let vadLastInterruptAt = 0;
      function u16ToBytesLE(v) {
        return [v & 255, v >> 8 & 255];
      }
      function u32ToBytesLE(v) {
        return [v & 255, v >> 8 & 255, v >> 16 & 255, v >> 24 & 255];
      }
      function buildWavBytes(pcmBytes, sampleRate) {
        const numChannels = 1;
        const bitsPerSample = 16;
        const byteRate = sampleRate * numChannels * (bitsPerSample / 8);
        const blockAlign = numChannels * (bitsPerSample / 8);
        const dataSize = pcmBytes.byteLength;
        const buffer = new ArrayBuffer(44 + dataSize);
        const view = new Uint8Array(buffer);
        const writeStr = (offset, s) => {
          for (let i = 0; i < s.length; i++)
            view[offset + i] = s.charCodeAt(i);
        };
        let o = 0;
        writeStr(o, "RIFF");
        o += 4;
        view.set(new Uint8Array(u32ToBytesLE(36 + dataSize)), o);
        o += 4;
        writeStr(o, "WAVE");
        o += 4;
        writeStr(o, "fmt ");
        o += 4;
        view.set(new Uint8Array(u32ToBytesLE(16)), o);
        o += 4;
        view.set(new Uint8Array(u16ToBytesLE(1)), o);
        o += 2;
        view.set(new Uint8Array(u16ToBytesLE(numChannels)), o);
        o += 2;
        view.set(new Uint8Array(u32ToBytesLE(sampleRate)), o);
        o += 4;
        view.set(new Uint8Array(u32ToBytesLE(byteRate)), o);
        o += 4;
        view.set(new Uint8Array(u16ToBytesLE(blockAlign)), o);
        o += 2;
        view.set(new Uint8Array(u16ToBytesLE(bitsPerSample)), o);
        o += 2;
        writeStr(o, "data");
        o += 4;
        view.set(new Uint8Array(u32ToBytesLE(dataSize)), o);
        o += 4;
        view.set(new Uint8Array(pcmBytes), o);
        return buffer;
      }
      function readFileBase64WithTimeout(fs, filePath, timeoutMs = 2e3) {
        return new Promise((resolve, reject) => {
          let done = false;
          const timer = setTimeout(() => {
            if (done)
              return;
            done = true;
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:277", "[readFile] timeout", filePath);
            reject(new Error("readFile timeout"));
          }, timeoutMs);
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:281", "[readFile] start", filePath);
          fs.readFile({
            filePath,
            encoding: "base64",
            success: (r) => {
              var _a;
              if (done)
                return;
              done = true;
              clearTimeout(timer);
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:289", "[readFile] success len", (_a = r == null ? void 0 : r.data) == null ? void 0 : _a.length);
              resolve(r == null ? void 0 : r.data);
            },
            fail: (e) => {
              if (done)
                return;
              done = true;
              clearTimeout(timer);
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:296", "[readFile] fail", e);
              reject(e);
            }
          });
        });
      }
      function readPcmArrayBufferWithFallback(filePath) {
        return new Promise(async (resolve, reject) => {
          var _a;
          try {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:306", "[readPcm] start", filePath);
            if (typeof uni.getFileSystemManager === "function") {
              const fs = uni.getFileSystemManager();
              for (let i = 0; i < 5; i++) {
                try {
                  formatAppLog("log", "at pages/voice/AIVoiceCall.vue:311", "[readPcm] attempt", i + 1);
                  const b64 = await readFileBase64WithTimeout(fs, filePath, 2e3);
                  if (b64) {
                    const buf = uni.base64ToArrayBuffer(b64);
                    formatAppLog("log", "at pages/voice/AIVoiceCall.vue:315", "[readPcm] uni success byteLength", buf == null ? void 0 : buf.byteLength);
                    return resolve(buf);
                  }
                } catch (e) {
                  formatAppLog("log", "at pages/voice/AIVoiceCall.vue:319", "[readPcm] attempt", i + 1, "error", e);
                  if (i === 4)
                    throw e;
                  await new Promise((r) => setTimeout(r, 80));
                }
              }
            }
            if (typeof plus !== "undefined" && ((_a = plus.io) == null ? void 0 : _a.resolveLocalFileSystemURL)) {
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:328", "[readPcm] try plus.io", filePath);
              let plusPath = filePath;
              if (filePath.startsWith("_doc")) {
                plusPath = plus.io.convertLocalFileSystemURL(filePath);
                formatAppLog("log", "at pages/voice/AIVoiceCall.vue:332", "[readPcm] plusPath converted", plusPath);
              }
              plus.io.resolveLocalFileSystemURL(
                plusPath,
                (entry) => {
                  formatAppLog("log", "at pages/voice/AIVoiceCall.vue:337", "[readPcm] plus entry ok");
                  entry.file(
                    (file) => {
                      formatAppLog("log", "at pages/voice/AIVoiceCall.vue:340", "[readPcm] plus file ok");
                      const reader = new plus.io.FileReader();
                      reader.onloadend = (evt) => {
                        var _a2;
                        try {
                          const dataUrl = (_a2 = evt == null ? void 0 : evt.target) == null ? void 0 : _a2.result;
                          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:345", "[readPcm] plus FileReader dataUrl len", dataUrl == null ? void 0 : dataUrl.length);
                          if (!dataUrl)
                            return reject(new Error("FileReader empty"));
                          const base64 = dataUrl.split(",")[1];
                          const buf = uni.base64ToArrayBuffer(base64);
                          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:349", "[readPcm] plus converted byteLength", buf == null ? void 0 : buf.byteLength);
                          if (!buf)
                            return reject(new Error("base64ToArrayBuffer failed"));
                          resolve(buf);
                        } catch (e) {
                          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:353", "[readPcm] plus FileReader error", e);
                          reject(e);
                        }
                      };
                      reader.onerror = (e) => {
                        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:358", "[readPcm] plus FileReader onerror", e);
                        reject(e);
                      };
                      reader.readAsDataURL(file);
                    },
                    (e) => {
                      formatAppLog("log", "at pages/voice/AIVoiceCall.vue:364", "[readPcm] plus entry.file error", e);
                      reject(e);
                    }
                  );
                },
                (e) => {
                  formatAppLog("log", "at pages/voice/AIVoiceCall.vue:370", "[readPcm] plus resolveLocalFileSystemURL error", e);
                  reject(e);
                }
              );
              return;
            }
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:378", "[readPcm] no fallback available");
            reject(new Error("no file reader available"));
          } catch (e) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:381", "[readPcm] outer error", e);
            reject(e);
          }
        });
      }
      const displayMsg = vue.computed(() => {
        if (chatStore.error)
          return chatStore.error;
        const map = {
          listening: "你可以开始说话",
          thinking: "正在思考...",
          speaking: "正在说话...",
          idle: "连接中...",
          error: "连接失败"
        };
        return map[chatStore.voiceCallStatus] || "你可以开始说话";
      });
      async function checkPermission() {
        return new Promise((resolve) => {
          plus.android.requestPermissions(["android.permission.RECORD_AUDIO"], (e) => {
            if (e.deniedAlways.length > 0 || e.deniedPresent.length > 0) {
              uni.showModal({
                title: "权限提示",
                content: "语音通话需要录音权限，请前往设置开启",
                showCancel: false
              });
              resolve(false);
            } else {
              resolve(true);
            }
          });
        });
      }
      async function initRecorder() {
        var _a;
        const hasPermission = await checkPermission();
        if (!hasPermission)
          return;
        if (typeof uni.getRecorderManager !== "function") {
          if (typeof window === "undefined" || !((_a = navigator == null ? void 0 : navigator.mediaDevices) == null ? void 0 : _a.getUserMedia)) {
            uni.showModal({
              title: "提示",
              content: "当前环境不支持录音，请在 App 或小程序中测试语音通话功能。",
              showCancel: false
            });
            return;
          }
          if (h5MediaRecorder)
            return;
          try {
            h5MediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            const options = {};
            if (window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) {
              options.mimeType = "audio/webm;codecs=opus";
            } else if (window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported("audio/webm")) {
              options.mimeType = "audio/webm";
            }
            h5MediaRecorder = new MediaRecorder(h5MediaStream, options);
            h5MediaRecorder.onstart = () => {
              vadIsSpeaking = false;
              vadHasSpeechInSegment = false;
              vadLastSpeakAt = Date.now();
              vadNoiseFloor = 0;
              vadNoiseSamples = 0;
              h5Chunks = [];
            };
            h5MediaRecorder.ondataavailable = (e) => {
              if ((e == null ? void 0 : e.data) && e.data.size > 0)
                h5Chunks.push(e.data);
            };
            const blobToBase64 = (blob) => new Promise((resolve, reject) => {
              const reader = new FileReader();
              reader.onloadend = () => resolve(reader.result);
              reader.onerror = reject;
              reader.readAsDataURL(blob);
            });
            h5MediaRecorder.onstop = async () => {
              var _a2;
              try {
                if (chatStore.isMuted || chatStore.voiceCallStatus === "error")
                  return;
                if (!wsRef.current)
                  return;
                if (!h5Chunks.length)
                  return;
                const blob = new Blob(h5Chunks, { type: ((_a2 = h5Chunks[0]) == null ? void 0 : _a2.type) || "audio/webm" });
                const dataUrl = await blobToBase64(blob);
                const base64 = String(dataUrl || "").split(",")[1];
                if (base64 && wsRef.current)
                  await sendAudioBase64InChunks(base64);
              } finally {
                h5Chunks = [];
                if (shouldAutoRestartRecorder) {
                  setTimeout(() => {
                    if (!chatStore.isMuted && chatStore.voiceCallStatus !== "error") {
                      startRecording();
                    }
                  }, 120);
                }
              }
            };
          } catch (e) {
            formatAppLog("error", "at pages/voice/AIVoiceCall.vue:491", "H5 获取麦克风失败:", e);
            uni.showToast({ title: "无法获取麦克风权限", icon: "none" });
          }
          return;
        }
        recorder = uni.getRecorderManager();
        if (!recorder)
          return;
        recorder.onStart(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:501", "开始录音");
          vadIsSpeaking = false;
          vadHasSpeechInSegment = false;
          vadLastSpeakAt = Date.now();
          vadNoiseFloor = 0;
          vadNoiseSamples = 0;
        });
        recorder.onFrameRecorded((res) => {
          if (chatStore.isMuted || chatStore.voiceCallStatus === "error")
            return;
          if (!res || !res.frameBuffer)
            return;
          const pcm = new Int16Array(res.frameBuffer);
          if (!pcm.length)
            return;
          let sum = 0;
          for (let i = 0; i < pcm.length; i++) {
            const v = pcm[i] / 32768;
            sum += v * v;
          }
          const rms = Math.sqrt(sum / pcm.length);
          const now = Date.now();
          if (vadNoiseSamples < 120) {
            vadNoiseFloor = (vadNoiseFloor * vadNoiseSamples + rms) / (vadNoiseSamples + 1);
            vadNoiseSamples += 1;
          }
          const threshold = Math.max(0.015, vadNoiseFloor * 3.2);
          const isSpeech = rms > threshold;
          if (isSpeech) {
            vadLastSpeakAt = now;
            vadHasSpeechInSegment = true;
            if (!vadIsSpeaking) {
              vadIsSpeaking = true;
              if ((chatStore.voiceCallStatus === "speaking" || chatStore.voiceCallStatus === "thinking") && now - vadLastInterruptAt > VAD_INTERRUPT_COOLDOWN_MS) {
                vadLastInterruptAt = now;
                handleInterrupt();
              }
            }
            return;
          }
          if (vadHasSpeechInSegment && now - vadLastSpeakAt >= VAD_SILENCE_MS) {
            vadIsSpeaking = false;
            stopRecording();
            chatStore.setVoiceCallStatus("thinking");
          }
        });
        recorder.onStop((res) => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:558", "录音停止", res.tempFilePath);
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:559", "[onStop] status:", chatStore.voiceCallStatus, "muted:", chatStore.isMuted);
          if (chatStore.isMuted || chatStore.voiceCallStatus === "error") {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:561", "[onStop] ignored: muted or error");
            return;
          }
          if (!res || !res.tempFilePath) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:565", "[onStop] ignored: missing tempFilePath", res);
            return;
          }
          if (!wsRef.current) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:569", "[onStop] ignored: wsRef.current is null");
            return;
          }
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:572", "[onStop] wsRef.current:", wsRef.current);
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:574", "[onStop] reading pcm...");
          readPcmArrayBufferWithFallback(res.tempFilePath).then((pcmBuffer) => {
            try {
              if (!pcmBuffer || !pcmBuffer.byteLength) {
                formatAppLog("error", "at pages/voice/AIVoiceCall.vue:579", "PCM buffer empty");
                return;
              }
              const wavBuffer = buildWavBytes(pcmBuffer, 16e3);
              const base64 = uni.arrayBufferToBase64(wavBuffer);
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:584", "[audio] wav base64 len:", (base64 == null ? void 0 : base64.length) || 0);
              if (base64 && wsRef.current) {
                void sendAudioBase64InChunks(base64);
              }
            } catch (e) {
              formatAppLog("error", "at pages/voice/AIVoiceCall.vue:589", "处理录音数据失败:", e);
            }
          }).catch((e) => {
            formatAppLog("error", "at pages/voice/AIVoiceCall.vue:593", "读取录音文件失败:", e);
          });
          if (shouldAutoRestartRecorder) {
            setTimeout(() => {
              if (!chatStore.isMuted && chatStore.voiceCallStatus !== "error") {
                startRecording();
              }
            }, 120);
          }
        });
        recorder.onError((err) => {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:606", "录音错误:", err);
          uni.showToast({ title: "录音失败，请检查权限", icon: "none" });
        });
      }
      function startRecording() {
        if (recorder && typeof recorder.start === "function") {
          recorder.start({
            duration: 6e5,
            // 最长10分钟
            sampleRate: 16e3,
            numberOfChannels: 1,
            encodeBitRate: 48e3,
            format: "pcm",
            frameSize: 4
            // 每 4kb 触发一次分片
          });
          return;
        }
        if (h5MediaRecorder && h5MediaRecorder.state !== "recording") {
          h5MediaRecorder.start(250);
          return;
        }
        initRecorder().then(() => {
          if (recorder && typeof recorder.start === "function") {
            startRecording();
          } else if (h5MediaRecorder && h5MediaRecorder.state !== "recording") {
            h5MediaRecorder.start(250);
          }
        });
      }
      function stopRecording() {
        if (recorder && typeof recorder.stop === "function")
          recorder.stop();
        if (h5MediaRecorder && h5MediaRecorder.state === "recording")
          h5MediaRecorder.stop();
      }
      function handleSphereClick() {
        uni.vibrateShort({
          success: () => formatAppLog("log", "at pages/voice/AIVoiceCall.vue:646", "vibrate success")
        });
        {
          if (chatStore.voiceCallStatus === "speaking" || chatStore.voiceCallStatus === "thinking") {
            handleInterrupt();
          }
          return;
        }
      }
      function toggleSubtitle() {
        showSubtitle.value = !showSubtitle.value;
      }
      function handleMore() {
        uni.showActionSheet({
          itemList: ["静音模式", "通话设置", "关于心灯语音"],
          success: (res) => {
            if (res.tapIndex === 0) {
              chatStore.setMuted(!chatStore.isMuted);
              uni.showToast({ title: chatStore.isMuted ? "已静音" : "已取消静音", icon: "none" });
            } else if (res.tapIndex === 1) {
              uni.showToast({ title: "通话设置开发中", icon: "none" });
            } else if (res.tapIndex === 2) {
              uni.showModal({
                title: "关于心灯语音",
                content: "基于 GLM-4-Voice 的端到端全双工实时语音通话系统，提供低延迟、拟人化的交互体验。",
                showCancel: false
              });
            }
          }
        });
      }
      function selectScenario() {
        uni.showActionSheet({
          itemList: ["日常健康咨询", "急诊自救指导", "心理疏导建议", "中医调理方案"],
          success: (res) => {
            var _a;
            const scenarios = ["日常咨询", "急诊自救", "心理疏导", "中医调理"];
            const scenario = scenarios[res.tapIndex];
            uni.showToast({ title: `已切换至: ${scenario}`, icon: "none" });
            (_a = wsRef.current) == null ? void 0 : _a.send({
              type: "system_instruction",
              instruction: `switch_scenario:${scenario}`
            });
          }
        });
      }
      function handleKeyboard() {
        handleEnd();
      }
      function handleVideo() {
        uni.showToast({ title: "视频通话功能开发中", icon: "none" });
      }
      function genId() {
        return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
          const r = Math.random() * 16 | 0;
          const v = c === "x" ? r : r & 3 | 8;
          return v.toString(16);
        });
      }
      function getWsUrl() {
        const base = chatStore.wsBaseUrl || "ws://localhost:8008";
        const sessionId = chatStore.currentSessionId || "default";
        return `${base}/api/voice/ws/${sessionId}`;
      }
      function ensurePlayer() {
        if (innerAudio)
          return;
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:734", "[ensurePlayer] creating uni.createInnerAudioContext");
        innerAudio = uni.createInnerAudioContext();
        innerAudio.autoplay = false;
        innerAudio.format = "mp3";
        innerAudio.onCanplay(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:739", "[innerAudio] onCanplay");
          if (!isPlaying && preloadQueue.length > 0) {
            const nextPath = preloadQueue.shift();
            if (nextPath) {
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:743", "[innerAudio] onCanplay -> playing preloaded", nextPath);
              innerAudio.src = nextPath;
              isPlaying = true;
              innerAudio.play();
            }
          }
        });
        innerAudio.onPlay(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:751", "[innerAudio] onPlay");
        });
        innerAudio.onWaiting(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:754", "[innerAudio] onWaiting");
        });
        innerAudio.onEnded(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:757", "[innerAudio] onEnded");
          if (preloadQueue.length > 0) {
            const nextPath = preloadQueue.shift();
            if (nextPath) {
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:761", "[innerAudio] onEnded -> playing preloaded", nextPath);
              innerAudio.src = nextPath;
              isPlaying = true;
              innerAudio.play();
              preloadNext();
            }
          } else {
            isPlaying = false;
            playNext();
          }
        });
        innerAudio.onStop(() => {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:773", "[innerAudio] onStop");
          isPlaying = false;
        });
        innerAudio.onError((e) => {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:777", "[innerAudio] onError", e);
          isPlaying = false;
          playNext();
        });
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:781", "[innerAudio] player ready");
      }
      function stopAllAudio() {
        audioQueue.length = 0;
        preloadQueue.length = 0;
        isPlaying = false;
        if (innerAudio) {
          try {
            innerAudio.stop();
          } catch (e) {
          }
        }
      }
      function enqueueAudio(base64) {
        if (!base64) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:802", "[enqueueAudio] empty base64");
          return;
        }
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:805", "[enqueueAudio] base64 len", base64.length, "queue before", audioQueue.length);
        audioQueue.push(base64);
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:807", "[enqueueAudio] BEFORE calling playNext");
        try {
          playNext();
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:810", "[enqueueAudio] AFTER calling playNext");
        } catch (e) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:812", "[enqueueAudio] playNext() threw error", e);
        }
      }
      function enqueueAudioUrl(url) {
        if (!url) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:818", "[enqueueAudioUrl] empty url");
          return;
        }
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:821", "[enqueueAudioUrl] url", url, "queue before", audioQueue.length);
        const filename = `_doc/audio_${Date.now()}.mp3`;
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:825", "[enqueueAudioUrl] downloading with plus.downloader to", filename);
        const task = plus.downloader.createDownload(
          url,
          { filename },
          (download, status) => {
            if (status === 200) {
              const localPath = plus.io.convertLocalFileSystemURL(download.filename);
              formatAppLog("log", "at pages/voice/AIVoiceCall.vue:832", "[enqueueAudioUrl] download success, localPath", localPath);
              audioQueue.push(localPath);
              preloadNext();
              playNext();
            } else {
              formatAppLog("error", "at pages/voice/AIVoiceCall.vue:837", "[enqueueAudioUrl] download failed, status", status);
              playNext();
            }
          }
        );
        task.start();
      }
      function preloadNext() {
        const PRELOAD_TARGET = 3;
        if (audioQueue.length === 0)
          return;
        const target = isPlaying ? PRELOAD_TARGET : 1;
        while (preloadQueue.length < target && audioQueue.length > 0) {
          const nextPath = audioQueue.shift();
          if (nextPath && typeof nextPath === "string") {
            preloadQueue.push(nextPath);
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:874", "[preloadNext] preloading", nextPath);
          }
        }
      }
      function playNext() {
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:880", "[playNext] ENTRY isPlaying", isPlaying, "queue length", audioQueue.length);
        if (isPlaying) {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:882", "[playNext] already playing");
          return;
        }
        if (audioQueue.length === 0) {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:886", "[playNext] queue empty");
          return;
        }
        ensurePlayer();
        const item = audioQueue.shift();
        if (!item) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:893", "[playNext] item empty after shift");
          return;
        }
        const isPlayablePath = typeof item === "string" && (item.startsWith("http://") || item.startsWith("https://") || item.startsWith("file://") || item.startsWith("_doc/") || item.startsWith("/"));
        if (isPlayablePath) {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:907", "[playNext] playing src", item);
          innerAudio.src = item;
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:909", "[playNext] src set, calling play()");
          try {
            isPlaying = true;
            innerAudio.play();
          } catch (e) {
            formatAppLog("error", "at pages/voice/AIVoiceCall.vue:914", "[playNext] play error", e);
            isPlaying = false;
            playNext();
          }
          return;
        }
        formatAppLog("warn", "at pages/voice/AIVoiceCall.vue:922", "[playNext] unsupported item type, skipping");
        isPlaying = false;
        playNext();
      }
      function fallbackToDataURL(base64) {
        formatAppLog("log", "at pages/voice/AIVoiceCall.vue:928", "[playNext] fallback to data URL");
        innerAudio.src = `data:audio/wav;base64,${base64}`;
        try {
          isPlaying = true;
          innerAudio.play();
        } catch (e) {
          formatAppLog("error", "at pages/voice/AIVoiceCall.vue:934", "[playNext] fallback play error", e);
          isPlaying = false;
          playNext();
        }
      }
      function handleInterrupt() {
        {
          try {
            trtcCloud2 == null ? void 0 : trtcCloud2.sendCustomCmdMsg({
              cmdID: 4,
              data: JSON.stringify({
                type: 20001,
                sender: trtcUserId,
                receiver: [TRTC_BOT_USER_ID],
                payload: { id: genId(), timestamp: Date.now() }
              }),
              reliable: true,
              ordered: true
            });
          } catch (e) {
          }
          chatStore.setVoiceCallStatus("listening");
          return;
        }
      }
      function handleEnd() {
        {
          void stopTrtcCall().finally(() => {
            chatStore.resetVoiceBuffers();
            chatStore.setVoiceCallStatus("idle");
            chatStore.setError(null);
            emit("close");
          });
          return;
        }
      }
      function onWsMessage(msg) {
        var _a, _b;
        if (!msg || !msg.type)
          return;
        if (msg.type === "ping") {
          (_a = wsRef.current) == null ? void 0 : _a.send({ type: "pong" });
          return;
        }
        if (msg.type === "interrupt_ack") {
          stopAllAudio();
          chatStore.setVoiceCallStatus("listening");
          chatStore.updateLastAiMessage(chatStore.aiText + " (已打断)");
          return;
        }
        if (msg.type === "generation_start" && msg.generation_id) {
          stopAllAudio();
          chatStore.setActiveGenerationId(msg.generation_id);
          chatStore.resetAiText();
          chatStore.addMessage(false, "...");
          return;
        }
        if (msg.type === "status") {
          if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId)
            return;
          if (msg.status)
            chatStore.setVoiceCallStatus(msg.status);
          return;
        }
        if (msg.type === "transcript") {
          if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId)
            return;
          chatStore.setTranscript(msg.text);
          chatStore.resetAiText();
          if (msg.text && msg.text !== "开始处理音频流...") {
            chatStore.updateLastUserMessage(msg.text);
          }
          return;
        }
        if (msg.type === "text_delta") {
          if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId)
            return;
          chatStore.appendAiText(msg.text);
          chatStore.updateLastAiMessage(chatStore.aiText);
          return;
        }
        if (msg.type === "audio_response") {
          formatAppLog("log", "at pages/voice/AIVoiceCall.vue:1033", "[ws audio_response] seq", msg.seq, "data len", (_b = msg.data) == null ? void 0 : _b.length, "url", msg.url, "url_mp3", msg.url_mp3);
          if (Date.now() < (chatStore.ignoreAudioUntil || 0)) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:1035", "[ws audio_response] ignored: ignoreAudioUntil");
            return;
          }
          if (msg.generation_id && chatStore.activeGenerationId && msg.generation_id !== chatStore.activeGenerationId) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:1039", "[ws audio_response] ignored: generation_id mismatch");
            return;
          }
          const seq = Number(msg.seq || 0);
          if (seq && seq <= (chatStore.lastAudioSeq || 0)) {
            formatAppLog("log", "at pages/voice/AIVoiceCall.vue:1044", "[ws audio_response] ignored: seq too old", seq, chatStore.lastAudioSeq);
            return;
          }
          if (seq)
            chatStore.updateLastAudioSeq(seq);
          const urlToPlay = msg.url_mp3 || msg.url;
          if (urlToPlay) {
            enqueueAudioUrl(urlToPlay);
          } else if (msg.data) {
            enqueueAudio(msg.data);
          }
          return;
        }
      }
      function httpPost(path, data) {
        const baseUrl = chatStore.apiBaseUrl;
        return new Promise((resolve, reject) => {
          uni.request({
            url: `${baseUrl}${path}`,
            method: "POST",
            data,
            success: (res) => {
              var _a;
              if (res.statusCode >= 200 && res.statusCode < 300)
                resolve(res.data);
              else
                reject(new Error(((_a = res == null ? void 0 : res.data) == null ? void 0 : _a.detail) || `HTTP ${res.statusCode}`));
            },
            fail: (e) => reject(e)
          });
        });
      }
      async function startTrtcCall() {
        chatStore.resetVoiceBuffers();
        chatStore.setVoiceCallStatus("idle");
        chatStore.setError(null);
        trtcUserId = `${chatStore.userId || "guest"}_${String(Date.now()).slice(-6)}`;
        trtcRoomId = `room_${Date.now()}_${Math.random().toString(16).slice(2, 10)}`;
        trtcSessionId = genId();
        const micOk = await ensureMicPermission();
        if (!micOk) {
          chatStore.setError("麦克风权限未授予");
          chatStore.setVoiceCallStatus("error");
          return;
        }
        let sigResp;
        try {
          sigResp = await httpPost("/api/trtc/usersig", { user_id: trtcUserId, expire: 3600 });
        } catch (e) {
          chatStore.setError(`usersig 获取失败：${(e == null ? void 0 : e.message) || e}`);
          chatStore.setVoiceCallStatus("error");
          return;
        }
        try {
          trtcCloud2 = TrtcCloud.createInstance();
        } catch (e) {
          chatStore.setError(`TRTC 初始化失败：${(e == null ? void 0 : e.message) || e}`);
          chatStore.setVoiceCallStatus("error");
          return;
        }
        trtcCloud2.off("*");
        trtcCloud2.on("onError", (res) => {
          const code = (res == null ? void 0 : res.code) ?? res;
          const message = (res == null ? void 0 : res.message) ?? "";
          chatStore.setError(`TRTC错误：${code} ${message}`);
          chatStore.setVoiceCallStatus("error");
        });
        trtcCloud2.on("onEnterRoom", async (result) => {
          if (result <= 0) {
            chatStore.setError(`TRTC进房失败：${result}`);
            chatStore.setVoiceCallStatus("error");
            return;
          }
          try {
            trtcCloud2.enableAudioVolumeEvaluation(300);
            trtcCloud2.setAudioRoute(TRTCAudioRoute.TRTCAudioRouteSpeaker);
            trtcCloud2.startLocalAudio(TRTCAudioQuality.TRTCAudioQualitySpeech);
          } catch (e) {
          }
          chatStore.setVoiceCallStatus("listening");
          try {
            const startResp = await httpPost("/api/trtc/ai/start", {
              room_id: String(trtcRoomId),
              room_id_type: 1,
              target_user_id: trtcUserId,
              session_id: trtcSessionId,
              bot_user_id: "user_bot",
              stt_language: "zh",
              turn_detection_mode: 3,
              tts_config: {
                TTSType: "flow",
                VoiceId: "v-female-R2s4N9qJ",
                Model: "flow_01_turbo",
                Speed: 1,
                Volume: 1,
                Pitch: 0,
                Language: "zh"
              }
            });
            trtcTaskId = (startResp == null ? void 0 : startResp.task_id) || null;
          } catch (e) {
            chatStore.setError(`AI任务启动失败：${(e == null ? void 0 : e.message) || e}`);
            chatStore.setVoiceCallStatus("error");
          }
        });
        trtcCloud2.on("onExitRoom", () => {
          chatStore.setVoiceCallStatus("idle");
        });
        trtcCloud2.on("onUserVoiceVolume", (res) => {
          const now = Date.now();
          if (now - trtcLastInterruptAt < TRTC_INTERRUPT_COOLDOWN_MS)
            return;
          if (chatStore.voiceCallStatus !== "speaking" && chatStore.voiceCallStatus !== "thinking")
            return;
          const userVolumes = res == null ? void 0 : res.userVolumes;
          if (!Array.isArray(userVolumes))
            return;
          let localVol = 0;
          for (const it of userVolumes) {
            const uid = it == null ? void 0 : it.userId;
            const vol = Number((it == null ? void 0 : it.volume) ?? 0);
            if (!uid)
              localVol = Math.max(localVol, vol);
          }
          if (localVol >= TRTC_AUTO_INTERRUPT_VOLUME_THRESHOLD) {
            trtcLastInterruptAt = now;
            handleInterrupt();
          }
        });
        trtcCloud2.on("onRecvCustomCmdMsg", (payload) => {
          const cmdID = payload == null ? void 0 : payload.cmdID;
          const message = payload == null ? void 0 : payload.message;
          let parsed = null;
          try {
            parsed = typeof message === "string" ? JSON.parse(message) : null;
          } catch (e) {
            parsed = null;
          }
          let type = parsed == null ? void 0 : parsed.type;
          if (!type) {
            if (cmdID === 1)
              type = 1e4;
            else if (cmdID === 2)
              type = 10001;
            else if (cmdID === 3)
              type = 2e4;
            else if (cmdID === 4)
              type = 20001;
            else
              type = cmdID;
          }
          const p = (parsed == null ? void 0 : parsed.payload) || {};
          const status = (parsed == null ? void 0 : parsed.status) || (p == null ? void 0 : p.status);
          const state = p == null ? void 0 : p.state;
          if (type === 1e4) {
            const t = sanitizeDisplayText((p == null ? void 0 : p.text) || (parsed == null ? void 0 : parsed.text));
            if (t) {
              chatStore.setTranscript(t);
              chatStore.updateLastUserMessage(t);
            }
            return;
          }
          if (type === 10003) {
            if (status === "session_ready") {
              chatStore.setVoiceCallStatus("listening");
            }
            return;
          }
          if (type === 2e4) {
            const delta = sanitizeDisplayText((p == null ? void 0 : p.delta) || (p == null ? void 0 : p.text) || (parsed == null ? void 0 : parsed.text) || (parsed == null ? void 0 : parsed.data), 240);
            if (delta) {
              chatStore.appendAiText(delta);
              chatStore.updateLastAiMessage(chatStore.aiText);
            }
            return;
          }
          if (type === 10001) {
            if (typeof state === "number") {
              if (state === 1)
                chatStore.setVoiceCallStatus("listening");
              else if (state === 2)
                chatStore.setVoiceCallStatus("thinking");
              else if (state === 3)
                chatStore.setVoiceCallStatus("speaking");
              else
                chatStore.setVoiceCallStatus("listening");
            } else if (status) {
              const s = String(status);
              if (s === "listening" || s === "thinking" || s === "speaking" || s === "idle" || s === "error") {
                chatStore.setVoiceCallStatus(s);
              }
            }
            return;
          }
          if (type === 20001) {
            chatStore.setVoiceCallStatus("listening");
          }
        });
        try {
          trtcCloud2.enterRoom(
            {
              sdkAppId: Number((sigResp == null ? void 0 : sigResp.sdk_app_id) || (sigResp == null ? void 0 : sigResp.sdkAppId) || 0),
              userId: trtcUserId,
              userSig: (sigResp == null ? void 0 : sigResp.user_sig) || (sigResp == null ? void 0 : sigResp.userSig),
              roomId: 0,
              strRoomId: trtcRoomId
            },
            TRTCAppScene.TRTCAppSceneAudioCall
          );
        } catch (e) {
          chatStore.setError(`TRTC enterRoom 失败：${(e == null ? void 0 : e.message) || e}`);
          chatStore.setVoiceCallStatus("error");
        }
      }
      async function stopTrtcCall() {
        try {
          if (trtcTaskId) {
            await httpPost("/api/trtc/ai/stop", { task_id: trtcTaskId });
          }
        } catch (e) {
        }
        trtcTaskId = null;
        try {
          trtcCloud2 == null ? void 0 : trtcCloud2.stopLocalAudio();
        } catch (e) {
        }
        try {
          trtcCloud2 == null ? void 0 : trtcCloud2.exitRoom();
        } catch (e) {
        }
        try {
          TrtcCloud.destroyInstance();
        } catch (e) {
        }
        trtcCloud2 = null;
      }
      vue.watch(
        () => chatStore.isMuted,
        (v) => {
          try {
            trtcCloud2 == null ? void 0 : trtcCloud2.muteLocalAudio(!!v);
          } catch (e) {
          }
        }
      );
      vue.onMounted(() => {
        {
          void startTrtcCall();
          return;
        }
      });
      vue.onUnmounted(() => {
        var _a;
        {
          void stopTrtcCall();
        }
        shouldAutoRestartRecorder = false;
        stopRecording();
        try {
          (_a = wsRef.current) == null ? void 0 : _a.close();
        } catch (e) {
        }
        wsRef.current = null;
        stopAllAudio();
        if (innerAudio) {
          try {
            innerAudio.stop();
            innerAudio.close();
          } catch (e) {
          }
          innerAudio = null;
        }
      });
      const __returned__ = { emit, muted, showSubtitle, wsRef, audioQueue, preloadQueue, get isPlaying() {
        return isPlaying;
      }, set isPlaying(v) {
        isPlaying = v;
      }, get innerAudio() {
        return innerAudio;
      }, set innerAudio(v) {
        innerAudio = v;
      }, get recorder() {
        return recorder;
      }, set recorder(v) {
        recorder = v;
      }, get shouldAutoRestartRecorder() {
        return shouldAutoRestartRecorder;
      }, set shouldAutoRestartRecorder(v) {
        shouldAutoRestartRecorder = v;
      }, get h5MediaStream() {
        return h5MediaStream;
      }, set h5MediaStream(v) {
        h5MediaStream = v;
      }, get h5MediaRecorder() {
        return h5MediaRecorder;
      }, set h5MediaRecorder(v) {
        h5MediaRecorder = v;
      }, get h5Chunks() {
        return h5Chunks;
      }, set h5Chunks(v) {
        h5Chunks = v;
      }, USE_TRTC, get trtcCloud() {
        return trtcCloud2;
      }, set trtcCloud(v) {
        trtcCloud2 = v;
      }, get trtcTaskId() {
        return trtcTaskId;
      }, set trtcTaskId(v) {
        trtcTaskId = v;
      }, get trtcUserId() {
        return trtcUserId;
      }, set trtcUserId(v) {
        trtcUserId = v;
      }, get trtcRoomId() {
        return trtcRoomId;
      }, set trtcRoomId(v) {
        trtcRoomId = v;
      }, get trtcSessionId() {
        return trtcSessionId;
      }, set trtcSessionId(v) {
        trtcSessionId = v;
      }, TRTC_BOT_USER_ID, TRTC_AUTO_INTERRUPT_VOLUME_THRESHOLD, TRTC_INTERRUPT_COOLDOWN_MS, get trtcLastInterruptAt() {
        return trtcLastInterruptAt;
      }, set trtcLastInterruptAt(v) {
        trtcLastInterruptAt = v;
      }, sanitizeDisplayText, ensureMicPermission, sendAudioBase64InChunks, get vadIsSpeaking() {
        return vadIsSpeaking;
      }, set vadIsSpeaking(v) {
        vadIsSpeaking = v;
      }, get vadHasSpeechInSegment() {
        return vadHasSpeechInSegment;
      }, set vadHasSpeechInSegment(v) {
        vadHasSpeechInSegment = v;
      }, get vadLastSpeakAt() {
        return vadLastSpeakAt;
      }, set vadLastSpeakAt(v) {
        vadLastSpeakAt = v;
      }, get vadNoiseFloor() {
        return vadNoiseFloor;
      }, set vadNoiseFloor(v) {
        vadNoiseFloor = v;
      }, get vadNoiseSamples() {
        return vadNoiseSamples;
      }, set vadNoiseSamples(v) {
        vadNoiseSamples = v;
      }, get vadLastInterruptAt() {
        return vadLastInterruptAt;
      }, set vadLastInterruptAt(v) {
        vadLastInterruptAt = v;
      }, VAD_SILENCE_MS, VAD_INTERRUPT_COOLDOWN_MS, u16ToBytesLE, u32ToBytesLE, buildWavBytes, readFileBase64WithTimeout, readPcmArrayBufferWithFallback, displayMsg, checkPermission, initRecorder, startRecording, stopRecording, handleSphereClick, toggleSubtitle, handleMore, selectScenario, handleKeyboard, handleVideo, genId, getWsUrl, ensurePlayer, stopAllAudio, enqueueAudio, enqueueAudioUrl, preloadNext, playNext, fallbackToDataURL, handleInterrupt, handleEnd, onWsMessage, httpPost, startTrtcCall, stopTrtcCall, computed: vue.computed, onMounted: vue.onMounted, onUnmounted: vue.onUnmounted, ref: vue.ref, watch: vue.watch, get chatStore() {
        return chatStore;
      }, get createVoiceWs() {
        return createVoiceWs;
      }, get TrtcCloud() {
        return TrtcCloud;
      }, get TRTCAudioQuality() {
        return TRTCAudioQuality;
      }, get TRTCAudioRoute() {
        return TRTCAudioRoute;
      }, get TRTCAppScene() {
        return TRTCAppScene;
      }, get permission() {
        return permission;
      } };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render$5(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createElementBlock("view", { class: "voice-page" }, [
      vue.createCommentVNode(" Top Bar "),
      vue.createElementVNode("view", { class: "nav-header" }, [
        vue.createElementVNode("view", { class: "nav-slot left" }, [
          vue.createElementVNode("view", {
            class: "nav-btn icon-bg",
            onClick: $setup.handleMore
          }, [
            (vue.openBlock(), vue.createElementBlock("svg", {
              width: "20",
              height: "20",
              viewBox: "0 0 24 24",
              fill: "none",
              stroke: "#fff",
              "stroke-width": "2",
              "stroke-linecap": "round",
              "stroke-linejoin": "round"
            }, [
              vue.createElementVNode("circle", {
                cx: "12",
                cy: "12",
                r: "1"
              }),
              vue.createElementVNode("circle", {
                cx: "19",
                cy: "12",
                r: "1"
              }),
              vue.createElementVNode("circle", {
                cx: "5",
                cy: "12",
                r: "1"
              })
            ]))
          ])
        ]),
        vue.createElementVNode("view", { class: "nav-slot center" }, [
          vue.createElementVNode("view", {
            class: "scenario-pill",
            onClick: $setup.selectScenario
          }, [
            (vue.openBlock(), vue.createElementBlock("svg", {
              width: "16",
              height: "16",
              viewBox: "0 0 24 24",
              fill: "none",
              stroke: "#fff",
              "stroke-width": "2",
              "stroke-linecap": "round",
              "stroke-linejoin": "round"
            }, [
              vue.createElementVNode("rect", {
                x: "3",
                y: "3",
                width: "7",
                height: "7",
                rx: "1"
              }),
              vue.createElementVNode("rect", {
                x: "14",
                y: "3",
                width: "7",
                height: "7",
                rx: "1"
              }),
              vue.createElementVNode("rect", {
                x: "14",
                y: "14",
                width: "7",
                height: "7",
                rx: "1"
              }),
              vue.createElementVNode("rect", {
                x: "3",
                y: "14",
                width: "7",
                height: "7",
                rx: "1"
              })
            ])),
            vue.createElementVNode("text", { class: "scenario-text" }, "选择情景")
          ])
        ]),
        vue.createElementVNode("view", { class: "nav-slot right" }, [
          vue.createElementVNode(
            "view",
            {
              class: vue.normalizeClass(["subtitle-pill", { active: $setup.showSubtitle }]),
              onClick: $setup.toggleSubtitle
            },
            [
              vue.createElementVNode("text", { class: "subtitle-text" }, "字幕")
            ],
            2
            /* CLASS */
          )
        ])
      ]),
      vue.createCommentVNode(" Center Sphere "),
      vue.createElementVNode("view", { class: "sphere-container" }, [
        vue.createElementVNode("view", {
          class: "sphere-wrapper",
          onClick: $setup.handleSphereClick
        }, [
          vue.createElementVNode("view", { class: "orbit orbit-1" }),
          vue.createElementVNode("view", { class: "orbit orbit-2" }),
          vue.createElementVNode(
            "view",
            {
              class: vue.normalizeClass(["glow-sphere", [$setup.chatStore.voiceCallStatus]])
            },
            [
              vue.createElementVNode("view", { class: "inner-blur" }),
              $setup.chatStore.voiceCallStatus === "speaking" ? (vue.openBlock(), vue.createElementBlock("view", {
                key: 0,
                class: "waveform"
              }, [
                (vue.openBlock(), vue.createElementBlock(
                  vue.Fragment,
                  null,
                  vue.renderList(18, (i) => {
                    return vue.createElementVNode("view", {
                      class: "wave-bar",
                      key: i
                    });
                  }),
                  64
                  /* STABLE_FRAGMENT */
                ))
              ])) : vue.createCommentVNode("v-if", true)
            ],
            2
            /* CLASS */
          )
        ])
      ]),
      vue.createCommentVNode(" Status & Transcript "),
      vue.createElementVNode("view", { class: "status-section" }, [
        $setup.chatStore.voiceCallStatus === "thinking" || $setup.chatStore.voiceCallStatus === "speaking" ? (vue.openBlock(), vue.createElementBlock("view", {
          key: 0,
          class: "dots-loader"
        }, [
          vue.createElementVNode("view", { class: "dot" }),
          vue.createElementVNode("view", { class: "dot" }),
          vue.createElementVNode("view", { class: "dot" })
        ])) : vue.createCommentVNode("v-if", true),
        vue.createElementVNode(
          "text",
          { class: "status-msg" },
          vue.toDisplayString($setup.displayMsg),
          1
          /* TEXT */
        ),
        $setup.showSubtitle && ($setup.chatStore.aiText || $setup.chatStore.transcript) ? (vue.openBlock(), vue.createElementBlock("scroll-view", {
          key: 1,
          class: "transcript-box",
          "scroll-y": "",
          "show-scrollbar": true
        }, [
          vue.createElementVNode(
            "text",
            { class: "transcript-text" },
            vue.toDisplayString($setup.chatStore.aiText || $setup.chatStore.transcript),
            1
            /* TEXT */
          )
        ])) : vue.createCommentVNode("v-if", true)
      ]),
      vue.createCommentVNode(" Bottom Controls "),
      vue.createElementVNode("view", { class: "controls-footer safe-bottom" }, [
        vue.createElementVNode(
          "view",
          {
            class: vue.normalizeClass(["control-btn", { active: $setup.chatStore.isMuted }]),
            onClick: _cache[0] || (_cache[0] = ($event) => $setup.chatStore.setMuted(!$setup.chatStore.isMuted))
          },
          [
            !$setup.chatStore.isMuted ? (vue.openBlock(), vue.createElementBlock("image", {
              key: 0,
              src: _imports_0$2,
              class: "control-icon",
              mode: "aspectFit"
            })) : (vue.openBlock(), vue.createElementBlock("image", {
              key: 1,
              src: _imports_1$1,
              class: "control-icon",
              mode: "aspectFit"
            }))
          ],
          2
          /* CLASS */
        ),
        vue.createElementVNode("view", {
          class: "control-btn",
          onClick: $setup.handleKeyboard
        }, [
          (vue.openBlock(), vue.createElementBlock("svg", {
            width: "24",
            height: "24",
            viewBox: "0 0 24 24",
            fill: "none",
            stroke: "#fff",
            "stroke-width": "2",
            "stroke-linecap": "round",
            "stroke-linejoin": "round"
          }, [
            vue.createElementVNode("rect", {
              x: "2",
              y: "4",
              width: "20",
              height: "16",
              rx: "2",
              ry: "2"
            }),
            vue.createElementVNode("line", {
              x1: "6",
              y1: "8",
              x2: "6",
              y2: "8"
            }),
            vue.createElementVNode("line", {
              x1: "10",
              y1: "8",
              x2: "10",
              y2: "8"
            }),
            vue.createElementVNode("line", {
              x1: "14",
              y1: "8",
              x2: "14",
              y2: "8"
            }),
            vue.createElementVNode("line", {
              x1: "18",
              y1: "8",
              x2: "18",
              y2: "8"
            }),
            vue.createElementVNode("line", {
              x1: "6",
              y1: "12",
              x2: "6",
              y2: "12"
            }),
            vue.createElementVNode("line", {
              x1: "10",
              y1: "12",
              x2: "10",
              y2: "12"
            }),
            vue.createElementVNode("line", {
              x1: "14",
              y1: "12",
              x2: "14",
              y2: "12"
            }),
            vue.createElementVNode("line", {
              x1: "18",
              y1: "12",
              x2: "18",
              y2: "12"
            }),
            vue.createElementVNode("line", {
              x1: "7",
              y1: "16",
              x2: "17",
              y2: "16"
            })
          ]))
        ]),
        vue.createElementVNode("view", {
          class: "control-btn",
          onClick: $setup.handleVideo
        }, [
          vue.createElementVNode("image", {
            src: _imports_3$1,
            class: "control-icon",
            mode: "aspectFit"
          })
        ]),
        vue.createElementVNode("view", {
          class: "control-btn end-btn",
          onClick: $setup.handleEnd
        }, [
          vue.createElementVNode("image", {
            src: _imports_3,
            class: "control-icon",
            mode: "aspectFit"
          })
        ])
      ])
    ]);
  }
  const PagesVoiceAIVoiceCall = /* @__PURE__ */ _export_sfc(_sfc_main$6, [["render", _sfc_render$5], ["__scopeId", "data-v-78a96842"], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/pages/voice/AIVoiceCall.vue"]]);
  const aiAvatarSrc$1 = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48ZGVmcz48bGluZWFyR3JhZGllbnQgaWQ9ImciIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiM2QkJDRkYiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM0RkQxRDEiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0idXJsKCNnKSIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjZmZmIj7lv4M8L3RleHQ+PC9zdmc+";
  const userAvatarSrc$1 = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0iI0UyRTNFOCIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjNkI2QjdCIj7nlKjmiLc8L3RleHQ+PC9zdmc+";
  const _sfc_main$5 = {
    __name: "MessageBubble",
    props: {
      content: String,
      isUser: Boolean,
      showActions: {
        type: Boolean,
        default: true
      }
    },
    emits: ["action"],
    setup(__props, { expose: __expose }) {
      __expose();
      const props = __props;
      function isThinking(text) {
        return text === "..." || text === "正在深度思考中..." || text === "正在为您绘图...";
      }
      function isImage(text) {
        if (!text)
          return false;
        return /^(http|https):\/\/.*\.(jpg|jpeg|png|gif|webp|bmp)$/i.test(text.trim());
      }
      function previewImage(url) {
        uni.previewImage({
          urls: [url]
        });
      }
      function handleAvatarError(e) {
        var _a, _b;
        const src = ((_a = e == null ? void 0 : e.detail) == null ? void 0 : _a.src) || ((_b = e == null ? void 0 : e.target) == null ? void 0 : _b.src);
        formatAppLog("warn", "at components/MessageBubble.vue:91", "Avatar image failed to load, path:", src);
      }
      function formatContent(text) {
        if (!text)
          return "";
        let html = text.replace(/\n/g, "<br/>").replace(/\*\*(.*?)\*\*/g, "<b>$1</b>");
        return html;
      }
      const __returned__ = { props, aiAvatarSrc: aiAvatarSrc$1, userAvatarSrc: userAvatarSrc$1, isThinking, isImage, previewImage, handleAvatarError, formatContent };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render$4(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createElementBlock(
      "view",
      {
        class: vue.normalizeClass(["message-wrapper", [$props.isUser ? "user" : "ai"]])
      },
      [
        !$props.isUser ? (vue.openBlock(), vue.createElementBlock("view", {
          key: 0,
          class: "avatar-box"
        }, [
          vue.createElementVNode("view", { class: "avatar ai-avatar" }, [
            vue.createElementVNode(
              "image",
              {
                src: $setup.aiAvatarSrc,
                class: "avatar-img",
                mode: "aspectFill",
                onError: $setup.handleAvatarError
              },
              null,
              32
              /* NEED_HYDRATION */
            )
          ])
        ])) : vue.createCommentVNode("v-if", true),
        vue.createElementVNode("view", { class: "content-box" }, [
          vue.createElementVNode(
            "view",
            {
              class: vue.normalizeClass(["bubble", {
                "with-actions": !$props.isUser && $props.showActions,
                "thinking": !$props.isUser && $setup.isThinking($props.content)
              }])
            },
            [
              $setup.isThinking($props.content) ? (vue.openBlock(), vue.createElementBlock("view", {
                key: 0,
                class: "thinking-loader"
              }, [
                vue.createElementVNode("view", { class: "dot" }),
                vue.createElementVNode("view", { class: "dot" }),
                vue.createElementVNode("view", { class: "dot" })
              ])) : $setup.isImage($props.content) ? (vue.openBlock(), vue.createElementBlock("image", {
                key: 1,
                src: $props.content,
                mode: "widthFix",
                class: "bubble-image",
                onClick: _cache[0] || (_cache[0] = ($event) => $setup.previewImage($props.content))
              }, null, 8, ["src"])) : (vue.openBlock(), vue.createElementBlock("rich-text", {
                key: 2,
                nodes: $setup.formatContent($props.content),
                class: "text"
              }, null, 8, ["nodes"])),
              vue.createCommentVNode(" AI Actions Tray (Image 3) "),
              !$props.isUser && $props.showActions && $props.content ? (vue.openBlock(), vue.createElementBlock("view", {
                key: 3,
                class: "actions-tray"
              }, [
                vue.createElementVNode("view", {
                  class: "action-btn",
                  onClick: _cache[1] || (_cache[1] = ($event) => _ctx.$emit("action", "copy"))
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "14",
                    height: "14",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("rect", {
                      x: "9",
                      y: "9",
                      width: "13",
                      height: "13",
                      rx: "2",
                      ry: "2"
                    }),
                    vue.createElementVNode("path", { d: "M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" })
                  ]))
                ]),
                vue.createElementVNode("view", {
                  class: "action-btn",
                  onClick: _cache[2] || (_cache[2] = ($event) => _ctx.$emit("action", "voice"))
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "14",
                    height: "14",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("polygon", { points: "11 5 6 9 2 9 2 15 6 15 11 19 11 5" }),
                    vue.createElementVNode("path", { d: "M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07" })
                  ]))
                ]),
                vue.createElementVNode("view", {
                  class: "action-btn",
                  onClick: _cache[3] || (_cache[3] = ($event) => _ctx.$emit("action", "favorite"))
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "14",
                    height: "14",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("polygon", { points: "12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" })
                  ]))
                ]),
                vue.createElementVNode("view", {
                  class: "action-btn",
                  onClick: _cache[4] || (_cache[4] = ($event) => _ctx.$emit("action", "share"))
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "14",
                    height: "14",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("circle", {
                      cx: "18",
                      cy: "5",
                      r: "3"
                    }),
                    vue.createElementVNode("circle", {
                      cx: "6",
                      cy: "12",
                      r: "3"
                    }),
                    vue.createElementVNode("circle", {
                      cx: "18",
                      cy: "19",
                      r: "3"
                    }),
                    vue.createElementVNode("line", {
                      x1: "8.59",
                      y1: "13.51",
                      x2: "15.42",
                      y2: "17.49"
                    }),
                    vue.createElementVNode("line", {
                      x1: "15.41",
                      y1: "6.51",
                      x2: "8.59",
                      y2: "10.49"
                    })
                  ]))
                ]),
                vue.createElementVNode("view", { class: "spacer" }),
                vue.createElementVNode("view", {
                  class: "action-btn refresh",
                  onClick: _cache[5] || (_cache[5] = ($event) => _ctx.$emit("action", "refresh"))
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "14",
                    height: "14",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("polyline", { points: "23 4 23 10 17 10" }),
                    vue.createElementVNode("path", { d: "M20.49 15a9 9 0 1 1-2.12-9.36L23 10" })
                  ]))
                ])
              ])) : vue.createCommentVNode("v-if", true)
            ],
            2
            /* CLASS */
          )
        ]),
        $props.isUser ? (vue.openBlock(), vue.createElementBlock("view", {
          key: 1,
          class: "avatar-box"
        }, [
          vue.createElementVNode("view", { class: "avatar user-avatar" }, [
            vue.createElementVNode(
              "image",
              {
                src: $setup.userAvatarSrc,
                class: "avatar-img",
                mode: "aspectFill",
                onError: $setup.handleAvatarError
              },
              null,
              32
              /* NEED_HYDRATION */
            )
          ])
        ])) : vue.createCommentVNode("v-if", true)
      ],
      2
      /* CLASS */
    );
  }
  const MessageBubble = /* @__PURE__ */ _export_sfc(_sfc_main$5, [["render", _sfc_render$4], ["__scopeId", "data-v-537f4398"], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/components/MessageBubble.vue"]]);
  const _sfc_main$4 = {
    __name: "ActionChips",
    props: {
      chips: {
        type: Array,
        default: () => [
          { label: "深度思考", type: "reasoning" },
          { label: "心灯 P图", type: "image" },
          { label: "打电话", type: "voice" },
          { label: "视频通话", type: "video" }
        ]
      }
    },
    emits: ["click"],
    setup(__props, { expose: __expose }) {
      __expose();
      const props = __props;
      const __returned__ = { props };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render$3(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createElementBlock("view", { class: "chips-scroll" }, [
      vue.createElementVNode("scroll-view", {
        "scroll-x": "",
        class: "chips-container",
        "show-scrollbar": false
      }, [
        (vue.openBlock(true), vue.createElementBlock(
          vue.Fragment,
          null,
          vue.renderList($props.chips, (chip, index) => {
            return vue.openBlock(), vue.createElementBlock("view", {
              key: index,
              class: vue.normalizeClass(["chip-item", { active: chip.active }]),
              onClick: ($event) => _ctx.$emit("click", chip)
            }, [
              vue.createElementVNode("view", { class: "chip-icon" }, [
                chip.type === "reasoning" ? (vue.openBlock(), vue.createElementBlock("svg", {
                  key: 0,
                  width: "16",
                  height: "16",
                  viewBox: "0 0 24 24",
                  fill: "none",
                  stroke: "currentColor",
                  "stroke-width": "2"
                }, [
                  vue.createElementVNode("path", { d: "M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" })
                ])) : chip.type === "image" ? (vue.openBlock(), vue.createElementBlock("svg", {
                  key: 1,
                  width: "16",
                  height: "16",
                  viewBox: "0 0 24 24",
                  fill: "none",
                  stroke: "currentColor",
                  "stroke-width": "2"
                }, [
                  vue.createElementVNode("rect", {
                    x: "3",
                    y: "3",
                    width: "18",
                    height: "18",
                    rx: "2",
                    ry: "2"
                  }),
                  vue.createElementVNode("circle", {
                    cx: "8.5",
                    cy: "8.5",
                    r: "1.5"
                  }),
                  vue.createElementVNode("polyline", { points: "21 15 16 10 5 21" })
                ])) : chip.type === "voice" ? (vue.openBlock(), vue.createElementBlock("svg", {
                  key: 2,
                  width: "16",
                  height: "16",
                  viewBox: "0 0 24 24",
                  fill: "none",
                  stroke: "currentColor",
                  "stroke-width": "2"
                }, [
                  vue.createElementVNode("path", { d: "M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z" })
                ])) : chip.type === "video" ? (vue.openBlock(), vue.createElementBlock("svg", {
                  key: 3,
                  width: "16",
                  height: "16",
                  viewBox: "0 0 24 24",
                  fill: "none",
                  stroke: "currentColor",
                  "stroke-width": "2"
                }, [
                  vue.createElementVNode("polygon", { points: "23 7 16 12 23 17 23 7" }),
                  vue.createElementVNode("rect", {
                    x: "1",
                    y: "5",
                    width: "15",
                    height: "14",
                    rx: "2",
                    ry: "2"
                  })
                ])) : chip.type === "suggestion" ? (vue.openBlock(), vue.createElementBlock(
                  vue.Fragment,
                  { key: 4 },
                  [
                    vue.createCommentVNode(" AI 建议图标 "),
                    (vue.openBlock(), vue.createElementBlock("svg", {
                      width: "14",
                      height: "14",
                      viewBox: "0 0 24 24",
                      fill: "none",
                      stroke: "#818cf8",
                      "stroke-width": "2.5"
                    }, [
                      vue.createElementVNode("path", { d: "M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" })
                    ]))
                  ],
                  2112
                  /* STABLE_FRAGMENT, DEV_ROOT_FRAGMENT */
                )) : vue.createCommentVNode("v-if", true)
              ]),
              vue.createElementVNode(
                "text",
                { class: "chip-text" },
                vue.toDisplayString(chip.label),
                1
                /* TEXT */
              )
            ], 10, ["onClick"]);
          }),
          128
          /* KEYED_FRAGMENT */
        ))
      ])
    ]);
  }
  const ActionChips = /* @__PURE__ */ _export_sfc(_sfc_main$4, [["render", _sfc_render$3], ["__scopeId", "data-v-fba50e98"], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/components/ActionChips.vue"]]);
  const _imports_0$1 = "/static/设置 (1).png";
  const _imports_0 = "/static/菜单.png";
  const _imports_1 = "/static/电话.png";
  const _imports_4 = "/static/加号.png";
  const aiAvatarSrc = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48ZGVmcz48bGluZWFyR3JhZGllbnQgaWQ9ImciIHgxPSIwIiB5MT0iMCIgeDI9IjEiIHkyPSIxIj48c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiM2QkJDRkYiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM0RkQxRDEiLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0idXJsKCNnKSIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjZmZmIj7lv4M8L3RleHQ+PC9zdmc+";
  const userAvatarSrc = "data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSI3MiIgaGVpZ2h0PSI3MiIgdmlld0JveD0iMCAwIDcyIDcyIj48Y2lyY2xlIGN4PSIzNiIgY3k9IjM2IiByPSIzNiIgZmlsbD0iI0UyRTNFOCIvPjx0ZXh0IHg9IjM2IiB5PSI0MiIgdGV4dC1hbmNob3I9Im1pZGRsZSIgZm9udC1mYW1pbHk9Ii1hcHBsZS1zeXN0ZW0sU2Vnb2UgVUksUm9ib3RvLEFyaWFsIiBmb250LXNpemU9IjI0IiBmb250LXdlaWdodD0iNzAwIiBmaWxsPSIjNkI2QjdCIj7nlKjmiLc8L3RleHQ+PC9zdmc+";
  const _sfc_main$3 = {
    __name: "index",
    setup(__props, { expose: __expose }) {
      __expose();
      const inputValue = vue.ref("");
      const searchQuery = vue.ref("");
      const scrollTop = vue.ref(0);
      const isSidebarOpen = vue.ref(false);
      const isSpeakerOn = vue.ref(true);
      function handleImageError(e) {
        formatAppLog("warn", "at pages/chat/index.vue:241", "Image failed to load:", e);
      }
      function handleMic() {
        uni.vibrateShort();
        uni.showToast({ title: "语音通话模式已开启", icon: "none" });
        openVoice();
      }
      function handlePlus() {
        uni.vibrateShort();
        uni.showToast({ title: "更多功能开发中", icon: "none" });
      }
      function handleCamera() {
        uni.chooseImage({
          count: 1,
          success: (res) => {
            uni.showToast({ title: "已选择图片，正在识别...", icon: "none" });
          }
        });
      }
      function toggleSpeaker() {
        isSpeakerOn.value = !isSpeakerOn.value;
        uni.showToast({ title: isSpeakerOn.value ? "已开启播报" : "已关闭播报", icon: "none" });
      }
      function handleSessionTitleClick() {
        uni.showToast({ title: "会话详情", icon: "none" });
      }
      function handleAiCreate() {
        uni.showToast({ title: "AI 创作功能开发中", icon: "none" });
        closeSidebar();
      }
      function handleDiscover() {
        uni.showToast({ title: "发现更多智能体", icon: "none" });
        closeSidebar();
      }
      function handleSidebarAction(type) {
        uni.vibrateShort();
        if (type === "settings") {
          uni.navigateTo({
            url: "/pages/settings/index"
          });
        } else {
          const map = {
            grid: "矩阵功能开发中",
            notice: "通知中心为空"
          };
          uni.showToast({ title: map[type], icon: "none" });
        }
      }
      const currentSessionTitle = vue.computed(() => {
        const session = chatStore.sessions.find((s) => s.id === chatStore.currentSessionId);
        return session ? session.title || "对话" : "医疗健康咨询助手";
      });
      const filteredSessions = vue.computed(() => {
        if (!searchQuery.value.trim())
          return chatStore.sessions;
        return chatStore.sessions.filter(
          (s) => (s.title || "").toLowerCase().includes(searchQuery.value.toLowerCase())
        );
      });
      const allChips = vue.computed(() => {
        const staticChips = [
          { label: "深度思考", type: "reasoning", active: chatStore.isReasoning },
          { label: "心灯 P图", type: "image", active: chatStore.isDrawing },
          { label: "打电话", type: "voice" }
        ];
        const suggestionChips = chatStore.quickReplies.map((reply) => ({
          label: reply.text,
          type: "suggestion",
          value: reply.text
        }));
        return [...staticChips, ...suggestionChips];
      });
      vue.watch(() => chatStore.messages.length, () => {
        scrollToBottom();
      }, { deep: true });
      vue.onMounted(async () => {
        await chatStore.fetchSessions();
        if (!chatStore.currentSessionId && chatStore.sessions.length > 0) {
          chatStore.switchSession(chatStore.sessions[0].id);
        }
      });
      function openDrawer() {
        uni.vibrateShort();
        isSidebarOpen.value = true;
      }
      function closeSidebar() {
        isSidebarOpen.value = false;
      }
      function switchAndClose(sessionId) {
        chatStore.switchSession(sessionId);
        closeSidebar();
      }
      function openVoice() {
        uni.vibrateShort();
        chatStore.setVoiceCallActive(true);
      }
      function closeVoice() {
        chatStore.setVoiceCallActive(false);
      }
      function onChipClick(chip) {
        uni.vibrateShort();
        if (chip.type === "reasoning") {
          const nextState = !chatStore.isReasoning;
          chatStore.setReasoning(nextState);
          uni.showToast({
            title: nextState ? "已开启深度思考" : "已关闭深度思考",
            icon: "none"
          });
        } else if (chip.type === "image") {
          const nextState = !chatStore.isDrawing;
          chatStore.setDrawing(nextState);
          uni.showToast({
            title: nextState ? "已开启绘图模式" : "已关闭绘图模式",
            icon: "none"
          });
        } else if (chip.type === "voice") {
          openVoice();
        } else if (chip.type === "video") {
          uni.showToast({ title: "视频通话功能开发中", icon: "none" });
        } else if (chip.type === "suggestion") {
          inputValue.value = chip.label;
          send();
        }
      }
      function handleMessageAction(action, msg) {
        switch (action) {
          case "copy":
            uni.setClipboardData({
              data: msg.content,
              success: () => {
              }
            });
            break;
          case "voice":
            speakText(msg.content);
            break;
          case "refresh":
            const msgIndex = chatStore.messages.findIndex((m) => m === msg);
            if (msgIndex > 0) {
              const prevMsg = chatStore.messages[msgIndex - 1];
              if (prevMsg.isUser) {
                inputValue.value = prevMsg.content;
                send();
              }
            }
            break;
          case "favorite":
            uni.vibrateShort();
            uni.showToast({ title: "已收藏", icon: "none" });
            break;
          case "share":
            uni.showToast({ title: "分享功能开发中", icon: "none" });
            break;
        }
      }
      let ttsAudio = null;
      function speakText(text) {
        if (!text)
          return;
        if (ttsAudio) {
          ttsAudio.stop();
          ttsAudio = null;
          return;
        }
        uni.showLoading({ title: "语音合成中..." });
        setTimeout(() => {
          uni.hideLoading();
          uni.showToast({ title: "开始播报", icon: "none" });
          formatAppLog("log", "at pages/chat/index.vue:464", "TTS Placeholder for:", text);
        }, 1e3);
      }
      function confirmDelete(session) {
        uni.showModal({
          title: "确认删除",
          content: `确定要删除会话 "${session.title || "无标题对话"}" 吗？`,
          success: (res) => {
            if (res.confirm) {
              chatStore.deleteSession(session.id);
            }
          }
        });
      }
      async function createNewSession() {
        uni.vibrateShort();
        uni.showLoading({ title: "正在开启新对话..." });
        const baseUrl = chatStore.apiBaseUrl;
        uni.request({
          url: `${baseUrl}/api/chat/sessions?user_id=${chatStore.userId}`,
          method: "POST",
          success: (res) => {
            uni.hideLoading();
            if (res.statusCode === 200) {
              chatStore.fetchSessions();
              chatStore.switchSession(res.data.id);
              closeSidebar();
              uni.showToast({ title: "新对话已开启", icon: "none" });
            }
          },
          fail: () => {
            uni.hideLoading();
            uni.showToast({ title: "创建失败", icon: "none" });
          }
        });
      }
      async function send() {
        if (!inputValue.value.trim())
          return;
        uni.vibrateShort();
        const text = inputValue.value;
        inputValue.value = "";
        chatStore.addMessage(true, text);
        scrollToBottom();
        chatStore.quickReplies = [];
        let aiPlaceholder = "";
        if (chatStore.isReasoning)
          aiPlaceholder = "正在深度思考中...";
        else if (chatStore.isDrawing)
          aiPlaceholder = "正在为您绘图...";
        chatStore.addMessage(false, aiPlaceholder);
        try {
          const baseUrl = chatStore.apiBaseUrl;
          const sessionId = chatStore.currentSessionId || "default";
          let fullContent = "";
          let sseBuffer = "";
          const requestTask = uni.request({
            url: `${baseUrl}/api/chat/sessions/${sessionId}/messages/stream`,
            method: "POST",
            data: {
              content: text,
              reasoning: chatStore.isReasoning,
              drawing: chatStore.isDrawing
            },
            enableChunked: true,
            // 开启分块传输
            header: {
              "Accept": "text/event-stream"
            },
            success: (res) => {
              formatAppLog("log", "at pages/chat/index.vue:542", "Stream finished");
              chatStore.isGenerating = false;
              chatStore.currentRequestTask = null;
            },
            fail: (err) => {
              formatAppLog("error", "at pages/chat/index.vue:547", "Stream request failed:", err);
              chatStore.updateLastAiMessage("抱歉，连接服务器失败。");
              chatStore.isGenerating = false;
              chatStore.currentRequestTask = null;
            }
          });
          chatStore.currentRequestTask = requestTask;
          chatStore.isGenerating = true;
          requestTask.onChunkReceived((res) => {
            const chunkStr = new TextDecoder("utf-8").decode(res.data);
            sseBuffer += chunkStr;
            const lines = sseBuffer.split("\n\n");
            sseBuffer = lines.pop() || "";
            for (const line of lines) {
              if (line.startsWith("data: ")) {
                const dataStr = line.slice(6).trim();
                if (!dataStr)
                  continue;
                try {
                  const data = JSON.parse(dataStr);
                  if (data.type === "start") {
                    chatStore.setRisk(data.risk_level, data.crisis_detected);
                  } else if (data.type === "content" && data.content) {
                    fullContent += data.content;
                    chatStore.updateLastAiMessage(fullContent);
                    scrollToBottom();
                  } else if (data.type === "done") {
                    if (data.quick_replies) {
                      chatStore.quickReplies = data.quick_replies;
                    }
                    chatStore.isGenerating = false;
                    chatStore.currentRequestTask = null;
                  } else if (data.type === "error") {
                    chatStore.updateLastAiMessage("出错了：" + data.content);
                    chatStore.isGenerating = false;
                  }
                } catch (e) {
                  formatAppLog("warn", "at pages/chat/index.vue:593", "Failed to parse SSE line:", line, e);
                }
              }
            }
          });
        } catch (e) {
          chatStore.updateLastAiMessage("网络连接异常");
          chatStore.isGenerating = false;
        }
      }
      function callEmergency() {
        uni.makePhoneCall({
          phoneNumber: "120",
          // 默认紧急电话
          success: () => formatAppLog("log", "at pages/chat/index.vue:609", "拨打成功"),
          fail: () => uni.showToast({ title: "拨打失败", icon: "none" })
        });
      }
      let isAutoScrolling = true;
      function onScroll(e) {
        const { scrollTop: currentPos, scrollHeight, clientHeight } = e.detail;
        const isAtBottom = scrollHeight - currentPos - clientHeight < 50;
        isAutoScrolling = isAtBottom;
      }
      function manualScrollToBottom() {
        isAutoScrolling = true;
        scrollToBottom();
      }
      function scrollToBottom() {
        if (!isAutoScrolling)
          return;
        vue.nextTick(() => {
          scrollTop.value = 999999;
          setTimeout(() => {
            scrollTop.value = 1e6 + Math.random();
          }, 100);
        });
      }
      const __returned__ = { inputValue, searchQuery, scrollTop, isSidebarOpen, isSpeakerOn, aiAvatarSrc, userAvatarSrc, handleImageError, handleMic, handlePlus, handleCamera, toggleSpeaker, handleSessionTitleClick, handleAiCreate, handleDiscover, handleSidebarAction, currentSessionTitle, filteredSessions, allChips, openDrawer, closeSidebar, switchAndClose, openVoice, closeVoice, onChipClick, handleMessageAction, get ttsAudio() {
        return ttsAudio;
      }, set ttsAudio(v) {
        ttsAudio = v;
      }, speakText, confirmDelete, createNewSession, send, callEmergency, get isAutoScrolling() {
        return isAutoScrolling;
      }, set isAutoScrolling(v) {
        isAutoScrolling = v;
      }, onScroll, manualScrollToBottom, scrollToBottom, ref: vue.ref, computed: vue.computed, nextTick: vue.nextTick, watch: vue.watch, onMounted: vue.onMounted, get chatStore() {
        return chatStore;
      }, AIVoiceCall: PagesVoiceAIVoiceCall, MessageBubble, ActionChips };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render$2(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createElementBlock("view", { class: "page-container" }, [
      vue.createCommentVNode(" Sidebar Drawer (Custom Overlay to match Image 2) "),
      vue.createElementVNode(
        "view",
        {
          class: vue.normalizeClass(["sidebar-overlay", { open: $setup.isSidebarOpen }]),
          onClick: $setup.closeSidebar
        },
        [
          vue.createElementVNode("view", { class: "sidebar-mask" }),
          vue.createElementVNode("view", {
            class: "sidebar-content",
            onClick: _cache[4] || (_cache[4] = vue.withModifiers(() => {
            }, ["stop"]))
          }, [
            vue.createCommentVNode(" Sidebar Search & New "),
            vue.createElementVNode("view", { class: "sidebar-header" }, [
              vue.createElementVNode("view", { class: "search-row" }, [
                vue.createElementVNode("view", { class: "search-box" }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "18",
                    height: "18",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#8e8e93",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("circle", {
                      cx: "11",
                      cy: "11",
                      r: "8"
                    }),
                    vue.createElementVNode("line", {
                      x1: "21",
                      y1: "21",
                      x2: "16.65",
                      y2: "16.65"
                    })
                  ])),
                  vue.withDirectives(vue.createElementVNode(
                    "input",
                    {
                      type: "text",
                      "onUpdate:modelValue": _cache[0] || (_cache[0] = ($event) => $setup.searchQuery = $event),
                      placeholder: "搜索...",
                      class: "search-input"
                    },
                    null,
                    512
                    /* NEED_PATCH */
                  ), [
                    [vue.vModelText, $setup.searchQuery]
                  ])
                ]),
                vue.createElementVNode("view", {
                  class: "new-chat-btn",
                  onClick: $setup.createNewSession
                }, [
                  (vue.openBlock(), vue.createElementBlock("svg", {
                    width: "20",
                    height: "20",
                    viewBox: "0 0 24 24",
                    fill: "none",
                    stroke: "#1a1a1b",
                    "stroke-width": "2",
                    "stroke-linecap": "round",
                    "stroke-linejoin": "round"
                  }, [
                    vue.createElementVNode("path", { d: "M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" }),
                    vue.createElementVNode("path", { d: "M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" })
                  ]))
                ])
              ])
            ]),
            vue.createCommentVNode(" Sidebar Menu Items "),
            vue.createElementVNode("scroll-view", {
              "scroll-y": "",
              class: "sidebar-scroll"
            }, [
              vue.createElementVNode("view", { class: "menu-group" }, [
                vue.createElementVNode("view", {
                  class: "menu-item active",
                  onClick: $setup.closeSidebar
                }, [
                  vue.createElementVNode("view", { class: "menu-icon-box ai-avatar-gradient" }, [
                    vue.createElementVNode(
                      "image",
                      {
                        src: $setup.aiAvatarSrc,
                        class: "menu-avatar",
                        mode: "aspectFill",
                        onError: $setup.handleImageError
                      },
                      null,
                      32
                      /* NEED_HYDRATION */
                    )
                  ]),
                  vue.createElementVNode("text", { class: "menu-label" }, "心灯")
                ]),
                vue.createElementVNode("view", {
                  class: "menu-item",
                  onClick: $setup.handleAiCreate
                }, [
                  vue.createElementVNode("view", { class: "menu-icon-box gray-border" }, [
                    (vue.openBlock(), vue.createElementBlock("svg", {
                      width: "18",
                      height: "18",
                      viewBox: "0 0 24 24",
                      fill: "none",
                      stroke: "#1a1a1b",
                      "stroke-width": "2",
                      "stroke-linecap": "round",
                      "stroke-linejoin": "round"
                    }, [
                      vue.createElementVNode("rect", {
                        x: "3",
                        y: "3",
                        width: "18",
                        height: "18",
                        rx: "2",
                        ry: "2"
                      }),
                      vue.createElementVNode("line", {
                        x1: "12",
                        y1: "8",
                        x2: "12",
                        y2: "16"
                      }),
                      vue.createElementVNode("line", {
                        x1: "8",
                        y1: "12",
                        x2: "16",
                        y2: "12"
                      })
                    ]))
                  ]),
                  vue.createElementVNode("text", { class: "menu-label" }, "AI 创作")
                ]),
                vue.createElementVNode("view", {
                  class: "menu-item",
                  onClick: $setup.handleDiscover
                }, [
                  vue.createElementVNode("view", { class: "menu-icon-box gray-border" }, [
                    (vue.openBlock(), vue.createElementBlock("svg", {
                      width: "18",
                      height: "18",
                      viewBox: "0 0 24 24",
                      fill: "none",
                      stroke: "#1a1a1b",
                      "stroke-width": "2",
                      "stroke-linecap": "round",
                      "stroke-linejoin": "round"
                    }, [
                      vue.createElementVNode("rect", {
                        x: "3",
                        y: "3",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "14",
                        y: "3",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "14",
                        y: "14",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "3",
                        y: "14",
                        width: "7",
                        height: "7",
                        rx: "1"
                      })
                    ]))
                  ]),
                  vue.createElementVNode("text", { class: "menu-label" }, "发现智能体")
                ])
              ]),
              vue.createCommentVNode(" History Section "),
              vue.createElementVNode("view", { class: "history-section" }, [
                vue.createElementVNode("text", { class: "section-title" }, "最近对话"),
                vue.createElementVNode("view", { class: "history-list" }, [
                  (vue.openBlock(true), vue.createElementBlock(
                    vue.Fragment,
                    null,
                    vue.renderList($setup.filteredSessions, (session) => {
                      return vue.openBlock(), vue.createElementBlock("view", {
                        key: session.id,
                        class: vue.normalizeClass(["history-item", { selected: $setup.chatStore.currentSessionId === session.id }]),
                        onClick: ($event) => $setup.switchAndClose(session.id),
                        onLongpress: ($event) => $setup.confirmDelete(session)
                      }, [
                        vue.createElementVNode(
                          "text",
                          { class: "history-text" },
                          vue.toDisplayString(session.title || "无标题对话"),
                          1
                          /* TEXT */
                        )
                      ], 42, ["onClick", "onLongpress"]);
                    }),
                    128
                    /* KEYED_FRAGMENT */
                  ))
                ])
              ])
            ]),
            vue.createCommentVNode(' Sidebar Floating "Back to Heart" Pill '),
            vue.createElementVNode("view", { class: "sidebar-footer-btn-area" }, [
              vue.createElementVNode("view", {
                class: "back-pill-btn",
                onClick: vue.withModifiers($setup.closeSidebar, ["stop"])
              }, [
                vue.createElementVNode("view", { class: "mini-pill-avatar" }, [
                  vue.createElementVNode(
                    "image",
                    {
                      src: $setup.aiAvatarSrc,
                      class: "pill-avatar-img",
                      mode: "aspectFill",
                      onError: $setup.handleImageError
                    },
                    null,
                    32
                    /* NEED_HYDRATION */
                  )
                ]),
                vue.createElementVNode("text", { class: "pill-text" }, "回到心灯")
              ])
            ]),
            vue.createCommentVNode(" Sidebar User Section "),
            vue.createElementVNode("view", { class: "sidebar-user-footer" }, [
              vue.createElementVNode("view", { class: "user-info-bar" }, [
                vue.createElementVNode("view", { class: "user-avatar-rect" }, [
                  vue.createElementVNode(
                    "image",
                    {
                      src: $setup.userAvatarSrc,
                      class: "user-avatar-img",
                      mode: "aspectFill",
                      onError: $setup.handleImageError
                    },
                    null,
                    32
                    /* NEED_HYDRATION */
                  )
                ]),
                vue.createElementVNode("text", { class: "user-nickname" }, "想睡懒觉."),
                vue.createElementVNode("view", { class: "user-actions" }, [
                  vue.createElementVNode("view", {
                    class: "action-icon-btn",
                    onClick: _cache[1] || (_cache[1] = ($event) => $setup.handleSidebarAction("grid"))
                  }, [
                    (vue.openBlock(), vue.createElementBlock("svg", {
                      width: "20",
                      height: "20",
                      viewBox: "0 0 24 24",
                      fill: "none",
                      stroke: "#1a1a1b",
                      "stroke-width": "2",
                      "stroke-linecap": "round",
                      "stroke-linejoin": "round"
                    }, [
                      vue.createElementVNode("rect", {
                        x: "3",
                        y: "3",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "14",
                        y: "3",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "14",
                        y: "14",
                        width: "7",
                        height: "7",
                        rx: "1"
                      }),
                      vue.createElementVNode("rect", {
                        x: "3",
                        y: "14",
                        width: "7",
                        height: "7",
                        rx: "1"
                      })
                    ]))
                  ]),
                  vue.createElementVNode("view", {
                    class: "action-icon-btn",
                    onClick: _cache[2] || (_cache[2] = ($event) => $setup.handleSidebarAction("notice"))
                  }, [
                    (vue.openBlock(), vue.createElementBlock("svg", {
                      width: "20",
                      height: "20",
                      viewBox: "0 0 24 24",
                      fill: "none",
                      stroke: "#1a1a1b",
                      "stroke-width": "2",
                      "stroke-linecap": "round",
                      "stroke-linejoin": "round"
                    }, [
                      vue.createElementVNode("path", { d: "M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" }),
                      vue.createElementVNode("path", { d: "M13.73 21a2 2 0 0 1-3.46 0" })
                    ]))
                  ]),
                  vue.createElementVNode("view", {
                    class: "action-icon-btn",
                    onClick: _cache[3] || (_cache[3] = ($event) => $setup.handleSidebarAction("settings"))
                  }, [
                    vue.createElementVNode("image", {
                      src: _imports_0$1,
                      class: "action-icon-img",
                      mode: "aspectFit"
                    })
                  ])
                ])
              ])
            ])
          ])
        ],
        2
        /* CLASS */
      ),
      vue.createCommentVNode(" Main Page (Reference Image 3) "),
      vue.createElementVNode("view", { class: "main-page" }, [
        vue.createCommentVNode(" Top Navigation (Image 3) "),
        vue.createElementVNode("view", { class: "main-header" }, [
          vue.createElementVNode("view", {
            class: "header-left",
            onClick: $setup.openDrawer
          }, [
            vue.createElementVNode("image", {
              src: _imports_0,
              class: "header-icon-img",
              mode: "aspectFit"
            })
          ]),
          vue.createElementVNode("view", {
            class: "header-center",
            onClick: $setup.handleSessionTitleClick
          }, [
            vue.createElementVNode("view", { class: "header-title-box" }, [
              vue.createElementVNode(
                "text",
                { class: "session-title-text" },
                vue.toDisplayString($setup.currentSessionTitle),
                1
                /* TEXT */
              ),
              vue.createElementVNode("text", { class: "chevron-text" }, "▾")
            ]),
            vue.createElementVNode("text", { class: "header-desc" }, "内容由 AI 生成")
          ]),
          vue.createElementVNode("view", { class: "header-right" }, [
            vue.createElementVNode("view", {
              class: "header-icon-btn",
              onClick: $setup.openVoice
            }, [
              vue.createElementVNode("image", {
                src: _imports_1,
                class: "header-icon-img",
                mode: "aspectFit"
              })
            ]),
            vue.createElementVNode("view", {
              class: "header-icon-btn",
              onClick: $setup.toggleSpeaker
            }, [
              vue.createElementVNode("image", {
                src: $setup.isSpeakerOn ? "/static/212喇叭 (1).png" : "/static/212喇叭.png",
                class: "header-icon-img",
                mode: "aspectFit"
              }, null, 8, ["src"])
            ])
          ])
        ]),
        vue.createCommentVNode(" 危机预警提示栏 "),
        $setup.chatStore.crisisDetected || $setup.chatStore.riskLevel !== "none" ? (vue.openBlock(), vue.createElementBlock(
          "view",
          {
            key: 0,
            class: vue.normalizeClass(["crisis-banner", $setup.chatStore.riskLevel])
          },
          [
            (vue.openBlock(), vue.createElementBlock("svg", {
              width: "16",
              height: "16",
              viewBox: "0 0 24 24",
              fill: "none",
              stroke: "currentColor",
              "stroke-width": "2"
            }, [
              vue.createElementVNode("path", { d: "M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" }),
              vue.createElementVNode("line", {
                x1: "12",
                y1: "9",
                x2: "12",
                y2: "13"
              }),
              vue.createElementVNode("line", {
                x1: "12",
                y1: "17",
                x2: "12.01",
                y2: "17"
              })
            ])),
            vue.createElementVNode(
              "text",
              { class: "crisis-text" },
              vue.toDisplayString($setup.chatStore.riskLevel === "high" ? "检测到高风险，建议立即寻求专业医疗救助" : "检测到潜在风险，请注意身心健康"),
              1
              /* TEXT */
            ),
            vue.createElementVNode("view", {
              class: "crisis-call",
              onClick: $setup.callEmergency
            }, "拨打求助")
          ],
          2
          /* CLASS */
        )) : vue.createCommentVNode("v-if", true),
        vue.createCommentVNode(" Chat Message List Area "),
        vue.createElementVNode("scroll-view", {
          "scroll-y": "",
          class: "chat-body",
          "scroll-top": $setup.scrollTop,
          "scroll-with-animation": "",
          onScroll: $setup.onScroll,
          "show-scrollbar": true
        }, [
          vue.createElementVNode("view", { class: "message-list" }, [
            (vue.openBlock(true), vue.createElementBlock(
              vue.Fragment,
              null,
              vue.renderList($setup.chatStore.messages, (msg, index) => {
                return vue.openBlock(), vue.createBlock($setup["MessageBubble"], {
                  key: index,
                  content: msg.content,
                  isUser: msg.isUser,
                  onAction: ($event) => $setup.handleMessageAction($event, msg)
                }, null, 8, ["content", "isUser", "onAction"]);
              }),
              128
              /* KEYED_FRAGMENT */
            ))
          ])
        ], 40, ["scroll-top"]),
        vue.createCommentVNode(" 回到最新消息按钮 "),
        !$setup.isAutoScrolling ? (vue.openBlock(), vue.createElementBlock("view", {
          key: 1,
          class: "back-to-bottom",
          onClick: $setup.manualScrollToBottom
        }, [
          (vue.openBlock(), vue.createElementBlock("svg", {
            width: "16",
            height: "16",
            viewBox: "0 0 24 24",
            fill: "none",
            stroke: "#007aff",
            "stroke-width": "2.5"
          }, [
            vue.createElementVNode("polyline", { points: "7 13 12 18 17 13" }),
            vue.createElementVNode("polyline", { points: "7 6 12 11 17 6" })
          ])),
          vue.createElementVNode("text", { class: "back-bottom-text" }, "回到最新")
        ])) : vue.createCommentVNode("v-if", true),
        vue.createCommentVNode(" Main Bottom Area (Image 3) "),
        vue.createElementVNode("view", { class: "main-footer safe-bottom" }, [
          vue.createVNode($setup["ActionChips"], {
            chips: $setup.allChips,
            onClick: $setup.onChipClick
          }, null, 8, ["chips"]),
          vue.createElementVNode("view", { class: "input-row-container" }, [
            vue.createElementVNode("view", {
              class: "camera-btn-box",
              onClick: $setup.handleCamera
            }, [
              vue.createElementVNode("image", {
                src: _imports_3$1,
                class: "camera-icon-img",
                mode: "aspectFit"
              })
            ]),
            vue.createElementVNode("view", { class: "input-capsule-bg" }, [
              vue.withDirectives(vue.createElementVNode(
                "textarea",
                {
                  "auto-height": "",
                  class: "chat-textarea",
                  "onUpdate:modelValue": _cache[5] || (_cache[5] = ($event) => $setup.inputValue = $event),
                  placeholder: "发消息...",
                  "placeholder-class": "chat-textarea-placeholder",
                  "cursor-spacing": 20
                },
                null,
                512
                /* NEED_PATCH */
              ), [
                [vue.vModelText, $setup.inputValue]
              ]),
              vue.createElementVNode("view", {
                class: "plus-btn-circle",
                onClick: $setup.handlePlus
              }, [
                vue.createElementVNode("image", {
                  src: _imports_4,
                  class: "plus-icon-img",
                  mode: "aspectFit"
                })
              ])
            ]),
            vue.createCommentVNode(" Send / Stop Button Outside the Capsule "),
            vue.createElementVNode("view", { class: "input-action-btn-box" }, [
              !$setup.chatStore.isGenerating ? (vue.openBlock(), vue.createElementBlock(
                "view",
                {
                  key: 0,
                  class: vue.normalizeClass(["send-btn-wrapper", { disabled: !$setup.inputValue.trim() }]),
                  onClick: _cache[6] || (_cache[6] = ($event) => $setup.inputValue.trim() ? $setup.send() : null)
                },
                [
                  vue.createElementVNode(
                    "view",
                    {
                      class: vue.normalizeClass(["send-arrow-circle", { disabled: !$setup.inputValue.trim() }])
                    },
                    [
                      vue.createElementVNode("text", { class: "send-arrow-text" }, "↑")
                    ],
                    2
                    /* CLASS */
                  )
                ],
                2
                /* CLASS */
              )) : (vue.openBlock(), vue.createElementBlock("view", {
                key: 1,
                class: "stop-btn-circle",
                onClick: _cache[7] || (_cache[7] = ($event) => $setup.chatStore.stopGeneration())
              }, [
                vue.createElementVNode("view", { class: "stop-inner-square" })
              ]))
            ])
          ])
        ])
      ]),
      vue.createCommentVNode(" Voice Call Overlay "),
      $setup.chatStore.isVoiceCallActive ? (vue.openBlock(), vue.createBlock($setup["AIVoiceCall"], {
        key: 0,
        onClose: $setup.closeVoice
      })) : vue.createCommentVNode("v-if", true)
    ]);
  }
  const PagesChatIndex = /* @__PURE__ */ _export_sfc(_sfc_main$3, [["render", _sfc_render$2], ["__scopeId", "data-v-5a559478"], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/pages/chat/index.vue"]]);
  const _sfc_main$2 = {
    __name: "index",
    setup(__props, { expose: __expose }) {
      __expose();
      function goBack() {
        uni.navigateBack({ delta: 1 });
      }
      const __returned__ = { goBack, AIVoiceCall: PagesVoiceAIVoiceCall };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render$1(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createBlock($setup["AIVoiceCall"], { onClose: $setup.goBack });
  }
  const PagesVoiceIndex = /* @__PURE__ */ _export_sfc(_sfc_main$2, [["render", _sfc_render$1], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/pages/voice/index.vue"]]);
  const _imports_2 = "/static/212喇叭 (1).png";
  const _sfc_main$1 = {
    __name: "index",
    setup(__props, { expose: __expose }) {
      __expose();
      const voiceEnabled = vue.ref(true);
      const imageEnabled = vue.ref(true);
      const quickReplyEnabled = vue.ref(true);
      function goBack() {
        uni.navigateBack();
      }
      function handleProfile() {
        uni.showToast({ title: "个人资料开发中", icon: "none" });
      }
      function handleLogout() {
        uni.showModal({
          title: "确认退出",
          content: "确定要退出登录吗？",
          success: (res) => {
            if (res.confirm) {
              uni.removeStorageSync("token");
              uni.removeStorageSync("userInfo");
              uni.showToast({
                title: "已退出登录",
                icon: "success",
                duration: 1500
              });
              setTimeout(() => {
                uni.reLaunch({
                  url: "/pages/chat/index"
                });
              }, 1500);
            }
          }
        });
      }
      function handleModel() {
        uni.showToast({ title: "模型选择开发中", icon: "none" });
      }
      function toggleVoice(e) {
        voiceEnabled.value = e.detail.value;
        uni.showToast({
          title: voiceEnabled.value ? "语音播放已开启" : "语音播放已关闭",
          icon: "none"
        });
      }
      function toggleImage(e) {
        imageEnabled.value = e.detail.value;
        uni.showToast({
          title: imageEnabled.value ? "图片识别已开启" : "图片识别已关闭",
          icon: "none"
        });
      }
      function toggleQuickReply(e) {
        quickReplyEnabled.value = e.detail.value;
        uni.showToast({
          title: quickReplyEnabled.value ? "快捷回复已开启" : "快捷回复已关闭",
          icon: "none"
        });
      }
      function handleHistory() {
        uni.showToast({ title: "历史记录开发中", icon: "none" });
      }
      function handleClearHistory() {
        uni.showModal({
          title: "确认清除",
          content: "确定要清除所有历史记录吗？此操作不可恢复。",
          success: (res) => {
            if (res.confirm) {
              uni.showToast({ title: "历史记录已清除", icon: "success" });
            }
          }
        });
      }
      function handleAbout() {
        uni.showToast({ title: "关于页面开发中", icon: "none" });
      }
      function handlePrivacy() {
        uni.showToast({ title: "隐私政策开发中", icon: "none" });
      }
      const __returned__ = { voiceEnabled, imageEnabled, quickReplyEnabled, goBack, handleProfile, handleLogout, handleModel, toggleVoice, toggleImage, toggleQuickReply, handleHistory, handleClearHistory, handleAbout, handlePrivacy, ref: vue.ref };
      Object.defineProperty(__returned__, "__isScriptSetup", { enumerable: false, value: true });
      return __returned__;
    }
  };
  function _sfc_render(_ctx, _cache, $props, $setup, $data, $options) {
    return vue.openBlock(), vue.createElementBlock("view", { class: "settings-page" }, [
      vue.createCommentVNode(" Header "),
      vue.createElementVNode("view", { class: "settings-header" }, [
        vue.createElementVNode("view", {
          class: "nav-left",
          onClick: $setup.goBack
        }, [
          vue.createElementVNode("text", { class: "nav-back" }, "←")
        ]),
        vue.createElementVNode("text", { class: "nav-title" }, "设置"),
        vue.createElementVNode("view", { class: "nav-right" })
      ]),
      vue.createCommentVNode(" Settings Content "),
      vue.createElementVNode("scroll-view", {
        class: "settings-content",
        "scroll-y": ""
      }, [
        vue.createCommentVNode(" User Section "),
        vue.createElementVNode("view", { class: "settings-section" }, [
          vue.createElementVNode("view", { class: "section-header" }, [
            vue.createElementVNode("text", { class: "section-title" }, "用户")
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handleProfile
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("image", {
                src: _imports_0,
                class: "item-icon",
                mode: "aspectFit"
              }),
              vue.createElementVNode("text", { class: "item-text" }, "个人资料")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-value" }, "想睡懒觉."),
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ])
        ]),
        vue.createCommentVNode(" AI Settings "),
        vue.createElementVNode("view", { class: "settings-section" }, [
          vue.createElementVNode("view", { class: "section-header" }, [
            vue.createElementVNode("text", { class: "section-title" }, "AI")
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handleModel
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("image", {
                src: _imports_1,
                class: "item-icon",
                mode: "aspectFit"
              }),
              vue.createElementVNode("text", { class: "item-text" }, "模型")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-value" }, "DeepSeek-Chat"),
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ]),
          vue.createElementVNode("view", { class: "setting-item" }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("image", {
                src: _imports_2,
                class: "item-icon",
                mode: "aspectFit"
              }),
              vue.createElementVNode("text", { class: "item-text" }, "语音播放")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("switch", {
                checked: $setup.voiceEnabled,
                onChange: $setup.toggleVoice,
                color: "#007aff"
              }, null, 40, ["checked"])
            ])
          ]),
          vue.createElementVNode("view", { class: "setting-item" }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("image", {
                src: _imports_3$1,
                class: "item-icon",
                mode: "aspectFit"
              }),
              vue.createElementVNode("text", { class: "item-text" }, "图片识别")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("switch", {
                checked: $setup.imageEnabled,
                onChange: $setup.toggleImage,
                color: "#007aff"
              }, null, 40, ["checked"])
            ])
          ])
        ]),
        vue.createCommentVNode(" Chat Settings "),
        vue.createElementVNode("view", { class: "settings-section" }, [
          vue.createElementVNode("view", { class: "section-header" }, [
            vue.createElementVNode("text", { class: "section-title" }, "对话")
          ]),
          vue.createElementVNode("view", { class: "setting-item" }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("image", {
                src: _imports_4,
                class: "item-icon",
                mode: "aspectFit"
              }),
              vue.createElementVNode("text", { class: "item-text" }, "快捷回复")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("switch", {
                checked: $setup.quickReplyEnabled,
                onChange: $setup.toggleQuickReply,
                color: "#007aff"
              }, null, 40, ["checked"])
            ])
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handleHistory
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("text", { class: "item-icon" }, "📝"),
              vue.createElementVNode("text", { class: "item-text" }, "历史记录")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-value" }, "全部"),
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handleClearHistory
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("text", { class: "item-icon" }, "🗑️"),
              vue.createElementVNode("text", { class: "item-text" }, "清除历史")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ])
        ]),
        vue.createCommentVNode(" About "),
        vue.createElementVNode("view", { class: "settings-section" }, [
          vue.createElementVNode("view", { class: "section-header" }, [
            vue.createElementVNode("text", { class: "section-title" }, "关于")
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handleAbout
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("text", { class: "item-icon" }, "ℹ️"),
              vue.createElementVNode("text", { class: "item-text" }, "版本")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-value" }, "1.0.0"),
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ]),
          vue.createElementVNode("view", {
            class: "setting-item",
            onClick: $setup.handlePrivacy
          }, [
            vue.createElementVNode("view", { class: "item-left" }, [
              vue.createElementVNode("text", { class: "item-text" }, "隐私政策")
            ]),
            vue.createElementVNode("view", { class: "item-right" }, [
              vue.createElementVNode("text", { class: "item-arrow" }, ">")
            ])
          ])
        ]),
        vue.createCommentVNode(" Logout "),
        vue.createElementVNode("view", { class: "logout-item" }, [
          vue.createElementVNode("button", {
            class: "logout-btn",
            onClick: $setup.handleLogout
          }, [
            vue.createElementVNode("text", { class: "logout-text" }, "退出登录")
          ])
        ])
      ])
    ]);
  }
  const PagesSettingsIndex = /* @__PURE__ */ _export_sfc(_sfc_main$1, [["render", _sfc_render], ["__scopeId", "data-v-a11b3e9a"], ["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/pages/settings/index.vue"]]);
  __definePage("pages/chat/index", PagesChatIndex);
  __definePage("pages/voice/index", PagesVoiceIndex);
  __definePage("pages/voice/AIVoiceCall", PagesVoiceAIVoiceCall);
  __definePage("pages/settings/index", PagesSettingsIndex);
  const _sfc_main = {
    onLaunch() {
      formatAppLog("log", "at App.vue:4", "App Launch");
    },
    onShow() {
      formatAppLog("log", "at App.vue:7", "App Show");
    },
    onHide() {
      formatAppLog("log", "at App.vue:10", "App Hide");
    }
  };
  const App = /* @__PURE__ */ _export_sfc(_sfc_main, [["__file", "E:/hqyj/AI-医疗助手/uniapp-vue3-yiliao/App.vue"]]);
  function createApp() {
    const app = vue.createVueApp(App);
    return {
      app
    };
  }
  const { app: __app__, Vuex: __Vuex__, Pinia: __Pinia__ } = createApp();
  uni.Vuex = __Vuex__;
  uni.Pinia = __Pinia__;
  __app__.provide("__globalStyles", __uniConfig.styles);
  __app__._component.mpType = "app";
  __app__._component.render = () => {
  };
  __app__.mount("#app");
})(Vue);
