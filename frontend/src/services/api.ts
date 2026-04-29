/**
 * API 服务 - 与后端通信
 */

import axios, { AxiosInstance } from 'axios'
import {
  AgentPlan,
  AnalysisMode,
  AppSettings,
  ChatSessionDetail,
  ChatSessionSummary,
  DeepSeekModelScale,
  LLMResponse,
  RetrievalResult,
  RetrievalStats,
  UploadResponse,
  Document,
  SearchFilters,
  SearchResult,
  FormulaListResult,
} from '@/types/api'

// API 客户端配置
export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api'
export const API_ORIGIN = API_BASE_URL.replace(/\/api\/?$/, '')

export function toAbsoluteApiUrl(path: string): string {
  if (!path) return path
  if (/^https?:\/\//i.test(path)) return path
  if (path.startsWith('/')) return `${API_ORIGIN}${path}`
  return `${API_ORIGIN}/${path}`
}

interface ChatStreamHandlers {
  onStatus?: (phase: string, message: string) => void
  onPlan?: (plan: AgentPlan) => void
  onSources?: (sources: RetrievalResult[]) => void
  onDelta?: (chunk: string) => void
  onFinal?: (response: LLMResponse) => void
}

class APIClient {
  private client: AxiosInstance

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE_URL,
      timeout: 60000,
      headers: {
        'Content-Type': 'application/json',
      },
    })

    // 添加响应拦截器
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        console.error('API Error:', error)
        if (axios.isAxiosError(error)) {
          const rawDetail =
            (error.response?.data as { detail?: unknown } | undefined)?.detail
          let detail = ''
          if (typeof rawDetail === 'string') {
            detail = rawDetail
          } else if (Array.isArray(rawDetail)) {
            detail = rawDetail
              .map((item) => {
                if (typeof item === 'string') return item
                if (item && typeof item === 'object') {
                  const record = item as Record<string, unknown>
                  return String(record.msg || record.message || JSON.stringify(record))
                }
                return String(item)
              })
              .filter(Boolean)
              .join('; ')
          } else if (rawDetail && typeof rawDetail === 'object') {
            detail = JSON.stringify(rawDetail)
          }
          return Promise.reject(new Error(detail || error.message))
        }
        return Promise.reject(error)
      }
    )
  }

  /**
   * 上传 PDF 文件
   */
  async uploadFile(file: File): Promise<UploadResponse> {
    const formData = new FormData()
    formData.append('file', file)

    const response = await this.client.post<UploadResponse>('/upload', formData, {
      timeout: 240000,
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })

    return response.data
  }

  /**
   * 获取文档列表
   */
  async getDocuments(
    page: number = 1,
    pageSize: number = 10
  ): Promise<SearchResult> {
    const response = await this.client.get<SearchResult>('/documents', {
      params: { page, page_size: pageSize },
    })

    return response.data
  }

  /**
   * 获取单个文档详情
   */
  async getDocument(id: string): Promise<Document> {
    const response = await this.client.get<Document>(`/documents/${id}`)

    return response.data
  }

  async deleteDocument(id: string): Promise<{
    status: string
    deleted_document_id: string
    removed_files: number
  }> {
    const response = await this.client.delete(`/documents/${id}`)
    return response.data
  }

  async getSettings(): Promise<AppSettings> {
    const response = await this.client.get<AppSettings>('/settings')
    return response.data
  }

  async updateSettings(payload: {
    analysis_mode?: AnalysisMode
    show_agent_debug?: boolean
    save_ai_debug_snapshots?: boolean
    deepseek_model_scale?: DeepSeekModelScale
  }): Promise<AppSettings> {
    const response = await this.client.post<AppSettings>('/settings', payload)
    return response.data
  }

  async setDeepSeekApiKey(apiKey: string): Promise<AppSettings> {
    const response = await this.client.post<AppSettings>('/settings/deepseek_api_key', {
      api_key: apiKey,
    })
    return response.data
  }

  async clearDeepSeekApiKey(): Promise<AppSettings> {
    const response = await this.client.delete<AppSettings>('/settings/deepseek_api_key')
    return response.data
  }

  async getFormulations(
    documentId?: string,
    page: number = 1,
    pageSize: number = 20
  ): Promise<FormulaListResult> {
    const response = await this.client.get<FormulaListResult>('/formulations', {
      params: {
        document_id: documentId || '',
        page,
        page_size: pageSize,
      },
    })

    return response.data
  }

  /**
   * 搜索文档
   */
  async search(filters: SearchFilters): Promise<SearchResult> {
    const response = await this.client.post<SearchResult>('/search', filters)

    return response.data
  }

  /**
   * 检索相关文献
   */
  async retrieve(
    query: string,
    topK: number = 5,
    filters?: object
  ): Promise<{ results: RetrievalResult[]; stats: RetrievalStats }> {
    const response = await this.client.post('/retrieve', {
      query,
      top_k: topK,
      filters,
    })

    return response.data
  }

  /**
   * 提问（非流式）
   */
  async ask(
    query: string,
    context?: string,
    useHistory: boolean = true,
    sessionId?: string,
    reasoningEnabled: boolean = false
  ): Promise<LLMResponse> {
    const response = await this.client.post<LLMResponse>(
      '/chat',
      {
        query,
        context,
        use_history: useHistory,
        session_id: sessionId,
        reasoning_enabled: reasoningEnabled,
      },
      {
        timeout: 180000,
      }
    )

    return response.data
  }

  /**
   * 流式提问
   */
  async askStream(
    query: string,
    context?: string,
    useHistory: boolean = true,
    sessionId?: string,
    reasoningEnabled: boolean = false,
    handlers?: ChatStreamHandlers
  ): Promise<void> {
    const response = await fetch(`${API_BASE_URL}/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        query,
        context,
        use_history: useHistory,
        session_id: sessionId,
        reasoning_enabled: reasoningEnabled,
      }),
    })
    if (!response.ok || !response.body) {
      throw new Error(`Stream request failed with status ${response.status}`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      const events = buffer.split('\n\n')
      buffer = events.pop() || ''

      for (const eventBlock of events) {
        const line = eventBlock
          .split('\n')
          .find((entry) => entry.trim().startsWith('data:'))
        if (!line) continue

        const payload = line.replace(/^data:\s*/, '')
        if (!payload) continue

        let event: unknown
        try {
          event = JSON.parse(payload)
        } catch {
          continue
        }

        if (!event || typeof event !== 'object') continue
        const typedEvent = event as {
          type?: string
          phase?: string
          message?: string
          content?: string
          source_documents?: RetrievalResult[]
          agent_plan?: AgentPlan
          response?: LLMResponse
        }

        if (typedEvent.type === 'status' && typedEvent.phase && typedEvent.message) {
          handlers?.onStatus?.(typedEvent.phase, typedEvent.message)
        } else if (typedEvent.type === 'plan' && typedEvent.agent_plan) {
          handlers?.onPlan?.(typedEvent.agent_plan)
        } else if (typedEvent.type === 'sources' && typedEvent.source_documents) {
          handlers?.onSources?.(typedEvent.source_documents)
        } else if (typedEvent.type === 'delta' && typeof typedEvent.content === 'string') {
          handlers?.onDelta?.(typedEvent.content)
        } else if (typedEvent.type === 'final' && typedEvent.response) {
          handlers?.onFinal?.(typedEvent.response)
        }
      }
    }
  }

  /**
   * 获取统计信息
   */
  async getStats(): Promise<{
    total_documents: number;
    total_metrics: number;
    total_formulations?: number;
    processing_documents: number;
  }> {
    const response = await this.client.get('/stats')

    return response.data
  }

  /**
   * 清空对话历史
   */
  async clearHistory(): Promise<void> {
    await this.client.post('/clear_history', {})
  }

  async clearSessionHistory(sessionId: string): Promise<void> {
    await this.client.post('/clear_history', null, {
      params: { session_id: sessionId },
    })
  }

  async listChatSessions(): Promise<ChatSessionSummary[]> {
    const response = await this.client.get<{ sessions: ChatSessionSummary[] }>('/chat/sessions')
    return response.data.sessions || []
  }

  async getChatSession(sessionId: string): Promise<ChatSessionDetail> {
    const response = await this.client.get<ChatSessionDetail>(`/chat/sessions/${sessionId}`)
    return response.data
  }

  async clearLibrary(): Promise<{
    status: string;
    removed_documents: number;
    removed_files: number;
  }> {
    const response = await this.client.post('/clear_library', {})
    return response.data
  }
}

// 导出单例
export const apiClient = new APIClient()
