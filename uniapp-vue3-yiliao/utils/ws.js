export function createVoiceWs({ url, onMessage, onOpen, onClose, onError }) {
  let socketTask = null
  let isClosing = false
  let reconnectCount = 0
  const maxReconnectAttempts = 3

  function connect() {
    if (isClosing) return
    
    socketTask = uni.connectSocket({
      url,
      success() {
        console.log('WebSocket connect success')
      },
      fail(err) {
        console.error('WebSocket connect fail:', err)
        if (reconnectCount < maxReconnectAttempts) {
          reconnectCount++
          setTimeout(connect, 2000)
        } else {
          onError?.(err)
        }
      }
    })

    socketTask.onOpen(() => {
      console.log('WebSocket opened')
      reconnectCount = 0
      onOpen?.()
    })

    socketTask.onClose((e) => {
      console.log('WebSocket closed:', e)
      if (!isClosing && reconnectCount < maxReconnectAttempts) {
        reconnectCount++
        setTimeout(connect, 2000)
      } else {
        onClose?.(e)
      }
    })

    socketTask.onError((e) => {
      console.error('WebSocket error:', e)
      if (!isClosing && reconnectCount < maxReconnectAttempts) {
        reconnectCount++
        setTimeout(connect, 2000)
      } else {
        onError?.(e)
      }
    })

    socketTask.onMessage((res) => {
      try {
        const data = JSON.parse(res.data)
        onMessage?.(data)
      } catch (e) {
        // ignore
      }
    })
  }

  connect()

  return {
    send(obj) {
      return new Promise((resolve) => {
        try {
          if (!socketTask) return resolve(false)
          socketTask.send({
            data: JSON.stringify(obj),
            success: () => resolve(true),
            fail: (err) => {
              console.error('WebSocket send fail:', err)
              resolve(false)
            }
          })
        } catch (e) {
          console.error('WebSocket send error:', e)
          resolve(false)
        }
      })
    },
    close() {
      isClosing = true
      try {
        if (socketTask) {
          socketTask.close()
        }
      } catch (e) {}
    }
  }
}
