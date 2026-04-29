/**
 * useChat Hook - multi-session chat logic with streaming updates
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { apiClient } from '@/services/api'
import { ChatMessage, ChatSessionSummary } from '@/types/api'
import { useAppStore } from '@/store/appStore'

interface UseChatReturn {
  messages: ChatMessage[]
  sessions: ChatSessionSummary[]
  activeSessionId: string | null
  isLoading: boolean
  error: string | null
  sendMessage: (query: string, context?: string, reasoningEnabled?: boolean) => Promise<void>
  createNewChat: () => void
  selectSession: (sessionId: string) => Promise<void>
  clearCurrentSession: () => Promise<void>
}

function buildInitialTitle(query: string): string {
  const cleaned = query.replace(/\s+/g, ' ').trim()
  if (!cleaned) return '新对话'
  const separators = ['。', '！', '？', '.', '!', '?', '，', ',', '；', ';', '：', ':']
  const hit = separators.find((separator) => cleaned.includes(separator))
  const firstPart = hit ? cleaned.split(hit, 1)[0].trim() : cleaned
  return (firstPart || cleaned).slice(0, 40)
}

function createSessionId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `chat-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

function normalizeMessages(sessionId: string, messages: Array<Record<string, any>>): ChatMessage[] {
  return messages.map((message, index) => ({
    id: String(message.id || `${sessionId}-history-${index}`),
    role: message.role === 'assistant' ? 'assistant' : 'user',
    content: String(message.content || ''),
    timestamp:
      typeof message.timestamp === 'number'
        ? message.timestamp
        : new Date(message.timestamp || Date.now() + index).getTime(),
    tokens_used: message.tokens_used,
    source_documents: message.source_documents,
    agent_plan: message.agent_plan,
  }))
}

export function useChat(): UseChatReturn {
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const initializedRef = useRef(false)
  const {
    messages,
    sessions,
    activeSessionId,
    addMessage,
    updateMessage,
    setMessages,
    clearMessages,
    setStreaming,
    setSessions,
    upsertSession,
    setActiveSessionId,
  } = useAppStore()

  useEffect(() => {
    if (initializedRef.current) return
    initializedRef.current = true

    const loadSessions = async () => {
      try {
        const serverSessions = await apiClient.listChatSessions()
        setSessions(serverSessions)

        if (activeSessionId) {
          const matched = serverSessions.find((session) => session.id === activeSessionId)
          if (matched) {
            const detail = await apiClient.getChatSession(activeSessionId)
            setMessages(normalizeMessages(activeSessionId, detail.messages || []))
            return
          }
        }

        if (serverSessions.length > 0) {
          const firstSession = serverSessions[0]
          setActiveSessionId(firstSession.id)
          const detail = await apiClient.getChatSession(firstSession.id)
          setMessages(normalizeMessages(firstSession.id, detail.messages || []))
          return
        }

        setMessages([])
      } catch (err) {
        console.error('加载对话列表失败:', err)
        setError(err instanceof Error ? err.message : '加载对话列表失败')
      }
    }

    void loadSessions()
  }, [activeSessionId, setActiveSessionId, setMessages, setSessions])

  const createNewChat = useCallback(() => {
    setActiveSessionId(null)
    clearMessages()
    setError(null)
  }, [clearMessages, setActiveSessionId])

  const selectSession = useCallback(
    async (sessionId: string) => {
      setIsLoading(true)
      setError(null)
      try {
        const detail = await apiClient.getChatSession(sessionId)
        setActiveSessionId(sessionId)
        setMessages(normalizeMessages(sessionId, detail.messages || []))
      } catch (err) {
        setError(err instanceof Error ? err.message : '加载对话失败')
      } finally {
        setIsLoading(false)
      }
    },
    [setActiveSessionId, setMessages]
  )

  const sendMessage = useCallback(
    async (query: string, context?: string, reasoningEnabled: boolean = false) => {
      if (!query.trim()) return

      const sessionId = activeSessionId || createSessionId()
      const isFirstMessageInSession = !activeSessionId || messages.length === 0
      const now = Date.now()
      const userMessage: ChatMessage = {
        id: `${sessionId}-user-${now}`,
        role: 'user',
        content: query,
        timestamp: now,
      }
      const assistantMessageId = `${sessionId}-assistant-${now + 1}`

      if (!activeSessionId) {
        setActiveSessionId(sessionId)
      }

      addMessage(userMessage)
      addMessage({
        id: assistantMessageId,
        role: 'assistant',
        content: '正在分析你的问题...',
        timestamp: now + 1,
      })

      if (isFirstMessageInSession) {
        upsertSession({
          id: sessionId,
          title: buildInitialTitle(query),
          created_at: new Date(now).toISOString(),
          updated_at: new Date(now).toISOString(),
          message_count: 2,
        })
      }

      setError(null)
      setIsLoading(true)
      setStreaming(true)

      try {
        let streamedContent = ''

        await apiClient.askStream(query, context, true, sessionId, reasoningEnabled, {
          onStatus: (_phase, message) => {
            if (!streamedContent) {
              updateMessage(assistantMessageId, { content: message })
            }
          },
          onPlan: (plan) => {
            updateMessage(assistantMessageId, { agent_plan: plan })
          },
          onSources: () => {},
          onDelta: (chunk) => {
            streamedContent += chunk
            updateMessage(assistantMessageId, { content: streamedContent })
          },
          onFinal: (response) => {
            updateMessage(assistantMessageId, {
              content: response.content || streamedContent || '已完成回答。',
              tokens_used: response.tokens_used,
              source_documents: response.source_documents,
              agent_plan: response.agent_plan,
            })
          },
        })

        const detail = await apiClient.getChatSession(sessionId)
        setMessages(normalizeMessages(sessionId, detail.messages || []))
        upsertSession({
          id: detail.id,
          title: detail.title,
          created_at: detail.created_at,
          updated_at: detail.updated_at,
          message_count: detail.messages?.length || 0,
        })
      } catch (err) {
        const errorMsg = err instanceof Error ? err.message : '发送消息失败'
        setError(errorMsg)
        updateMessage(assistantMessageId, {
          content: `发生错误：${errorMsg}`,
        })
      } finally {
        setIsLoading(false)
        setStreaming(false)
      }
    },
    [
      activeSessionId,
      addMessage,
      messages.length,
      setActiveSessionId,
      setMessages,
      setStreaming,
      updateMessage,
      upsertSession,
    ]
  )

  const clearCurrentSession = useCallback(async () => {
    const sessionId = activeSessionId
    clearMessages()
    setError(null)
    if (!sessionId) return
    try {
      await apiClient.clearSessionHistory(sessionId)
      const refreshed = await apiClient.listChatSessions()
      setSessions(refreshed)
      if (refreshed.length > 0) {
        const nextSession = refreshed[0]
        setActiveSessionId(nextSession.id)
        const detail = await apiClient.getChatSession(nextSession.id)
        setMessages(normalizeMessages(nextSession.id, detail.messages || []))
      } else {
        setActiveSessionId(null)
        setMessages([])
      }
    } catch (err) {
      console.error('清空对话失败:', err)
    }
  }, [activeSessionId, clearMessages, setActiveSessionId, setMessages, setSessions])

  return {
    messages,
    sessions,
    activeSessionId,
    isLoading,
    error,
    sendMessage,
    createNewChat,
    selectSession,
    clearCurrentSession,
  }
}

export default useChat
