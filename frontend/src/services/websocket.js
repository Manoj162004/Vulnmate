/**
 * WebSocket Service
 * Manages a persistent WebSocket connection to the VulnMate backend.
 * Provides event-based pub/sub for real-time updates.
 */

const WS_URL = 'ws://localhost:8000/ws'

class WebSocketService {
  constructor() {
    this.socket = null
    this.clientId = null
    this.reconnectAttempts = 0
    this.maxReconnectAttempts = 10
    this.reconnectDelay = 1500
    this.status = 'disconnected'
    this._listeners = new Map()
  }

  connect(clientId = `client-${Date.now()}`) {
    this.clientId = clientId
    this._createSocket()
  }

  _createSocket() {
    if (this.socket) {
      this.socket.onclose = null
      this.socket.close()
    }

    const url = `${WS_URL}/${this.clientId}`
    this.socket = new WebSocket(url)

    this.socket.onopen = () => {
      console.log('[WS] Connected')
      this.status = 'connected'
      this.reconnectAttempts = 0
      this._emit('connection_change', 'connected')
    }

    this.socket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        this._route(data)
      } catch (e) {
        console.warn('[WS] Parse error', e)
      }
    }

    this.socket.onclose = () => {
      console.log('[WS] Disconnected')
      this.status = 'disconnected'
      this._emit('connection_change', 'disconnected')
      this._scheduleReconnect()
    }

    this.socket.onerror = (error) => {
      console.error('[WS] Error', error)
      this._emit('error', error)
    }
  }

  _route(data) {
    // Emit to type-specific listeners
    this._emit(data.type, data)
    // Emit to catch-all listeners
    this._emit('*', data)
  }

  _scheduleReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) return
    this.reconnectAttempts++
    const delay = this.reconnectDelay * Math.min(this.reconnectAttempts, 5)
    setTimeout(() => this._createSocket(), delay)
  }

  send(type, payload = {}) {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type, ...payload }))
    }
  }

  on(event, callback) {
    if (!this._listeners.has(event)) this._listeners.set(event, [])
    this._listeners.get(event).push(callback)
    return () => this.off(event, callback) // returns unsubscribe fn
  }

  off(event, callback) {
    const list = this._listeners.get(event) || []
    this._listeners.set(event, list.filter(cb => cb !== callback))
  }

  _emit(event, data) {
    const callbacks = this._listeners.get(event) || []
    callbacks.forEach(cb => { try { cb(data) } catch (e) {} })
  }

  disconnect() {
    this.maxReconnectAttempts = 0
    this.socket?.close()
  }

  ping() {
    this.send('ping')
  }
}

export const ws = new WebSocketService()
export default ws
