import { useEffect, useRef, useCallback } from 'react'

const WS_BASE = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'
const MAX_RETRIES = 5
const BASE_DELAY_MS = 1000

export function useProjectWebSocket(projectId, onMessage) {
  const wsRef = useRef(null)
  const retriesRef = useRef(0)
  const mountedRef = useRef(true)

  const connect = useCallback(() => {
    if (!projectId || !mountedRef.current) return

    const token = localStorage.getItem('access_token')
    if (!token) return

    const url = `${WS_BASE}/ws/projects/${projectId}?token=${token}`
    const ws = new WebSocket(url)
    wsRef.current = ws

    ws.onopen = () => {
      retriesRef.current = 0
    }

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.event !== 'ping') {
          onMessage(data)
        }
      } catch {
        // Ignore parse errors
      }
    }

    ws.onclose = (event) => {
      if (!mountedRef.current) return
      if (event.code === 4001 || event.code === 4003) return // Auth error, don't retry

      if (retriesRef.current < MAX_RETRIES) {
        const delay = BASE_DELAY_MS * Math.pow(2, retriesRef.current)
        retriesRef.current += 1
        setTimeout(connect, delay)
      }
    }

    ws.onerror = () => {
      ws.close()
    }
  }, [projectId, onMessage])

  useEffect(() => {
    mountedRef.current = true
    connect()
    return () => {
      mountedRef.current = false
      wsRef.current?.close()
    }
  }, [connect])
}
