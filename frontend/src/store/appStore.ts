import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import { AppSettings, ChatMessage, ChatSessionSummary, Document } from '@/types/api'

function normalizeSettings(settings: AppSettings | null): AppSettings | null {
  if (!settings) return null
  return {
    ...settings,
    analysis_mode: 'external_ai',
    deepseek_model_scale: settings.deepseek_model_scale ?? 'flash',
    deepseek_model_name:
      settings.deepseek_model_name ||
      (settings.deepseek_model_scale === 'pro' ? 'deepseek-v4-pro' : 'deepseek-v4-flash'),
  }
}

interface AppState {
  language: 'zh' | 'en'
  isLoading: boolean
  error: string | null
  documents: Document[]
  currentDocument: Document | null
  settings: AppSettings | null
  sessions: ChatSessionSummary[]
  activeSessionId: string | null
  messages: ChatMessage[]
  isStreaming: boolean
  sidebarOpen: boolean
  setLanguage: (language: 'zh' | 'en') => void
  setLoading: (loading: boolean) => void
  setError: (error: string | null) => void
  setDocuments: (documents: Document[]) => void
  setCurrentDocument: (doc: Document | null) => void
  setSettings: (settings: AppSettings | null) => void
  setSessions: (sessions: ChatSessionSummary[]) => void
  upsertSession: (session: ChatSessionSummary) => void
  setActiveSessionId: (sessionId: string | null) => void
  addMessage: (message: ChatMessage) => void
  updateMessage: (id: string, updates: Partial<ChatMessage>) => void
  setMessages: (messages: ChatMessage[]) => void
  clearMessages: () => void
  setStreaming: (streaming: boolean) => void
  toggleSidebar: () => void
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      isLoading: false,
      language: 'zh',
      error: null,
      documents: [],
      currentDocument: null,
      settings: null,
      sessions: [],
      activeSessionId: null,
      messages: [],
      isStreaming: false,
      sidebarOpen: true,
      setLanguage: (language) => set({ language }),
      setLoading: (loading) => set({ isLoading: loading }),
      setError: (error) => set({ error }),
      setDocuments: (documents) => set({ documents }),
      setCurrentDocument: (doc) => set({ currentDocument: doc }),
      setSettings: (settings) => set({ settings: normalizeSettings(settings) }),
      setSessions: (sessions) => set({ sessions }),
      upsertSession: (session) =>
        set((state) => {
          const existing = state.sessions.find((item) => item.id === session.id)
          const sessions = existing
            ? state.sessions.map((item) => (item.id === session.id ? { ...item, ...session } : item))
            : [session, ...state.sessions]
          sessions.sort(
            (a, b) => new Date(b.updated_at || 0).getTime() - new Date(a.updated_at || 0).getTime()
          )
          return { sessions }
        }),
      setActiveSessionId: (activeSessionId) => set({ activeSessionId }),
      addMessage: (message) =>
        set((state) => ({
          messages: [...state.messages, message],
        })),
      setMessages: (messages) => set({ messages }),
      updateMessage: (id, updates) =>
        set((state) => ({
          messages: state.messages.map((message) =>
            message.id === id ? { ...message, ...updates } : message
          ),
        })),
      clearMessages: () => set({ messages: [] }),
      setStreaming: (streaming) => set({ isStreaming: streaming }),
      toggleSidebar: () =>
        set((state) => ({
          sidebarOpen: !state.sidebarOpen,
        })),
    }),
    {
      name: 'battery-agent-app-store',
      version: 3,
      migrate: (persistedState: any) => {
        if (!persistedState || typeof persistedState !== 'object') {
          return persistedState
        }
        return {
          ...persistedState,
          language: persistedState.language === 'en' ? 'en' : 'zh',
          settings: normalizeSettings(persistedState.settings ?? null),
        }
      },
      partialize: (state) => ({
        language: state.language,
        sessions: state.sessions,
        activeSessionId: state.activeSessionId,
        messages: state.messages,
        settings: state.settings,
        sidebarOpen: state.sidebarOpen,
      }),
    }
  )
)
