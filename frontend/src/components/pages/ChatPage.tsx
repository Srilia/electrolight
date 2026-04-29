import { useState } from 'react'
import ChatWindow from '@/components/features/ChatWindow'
import useChat from '@/hooks/useChat'
import useSearch from '@/hooks/useSearch'
import { useI18n } from '@/i18n'
import './ChatPage.css'

function ChatPage() {
  const {
    messages,
    sessions,
    activeSessionId,
    isLoading,
    sendMessage,
    createNewChat,
    selectSession,
    clearCurrentSession,
    error,
  } = useChat()
  const { results: sources } = useSearch()
  const { isEnglish } = useI18n()
  const [reasoningEnabled, setReasoningEnabled] = useState(false)

  const handleSendMessage = async (message: string) => {
    await sendMessage(message, undefined, reasoningEnabled)
  }

  return (
    <div className="chat-page">
      <div className="chat-header">
        <div>
          <h1>{isEnglish ? 'Research Chat' : '智能问答'}</h1>
          <p>
            {isEnglish
              ? 'Continue multi-turn conversations around the indexed literature. Sessions are saved automatically and named from the first question.'
              : '围绕已入库文献持续对话，系统会自动保存多轮会话，并根据第一轮问题生成标题。'}
          </p>
        </div>
        <label className="chat-reasoning-toggle">
          <input
            type="checkbox"
            checked={reasoningEnabled}
            onChange={(event) => setReasoningEnabled(event.target.checked)}
          />
          <span>{isEnglish ? 'Reasoning mode' : '开启推理模式'}</span>
        </label>
      </div>

      <div className="chat-container">
        <aside className="chat-session-panel">
          <div className="chat-session-header">
            <h3>{isEnglish ? 'Sessions' : '对话列表'}</h3>
            <button className="new-chat-btn" onClick={createNewChat}>
              {isEnglish ? 'New Chat' : '新建对话'}
            </button>
          </div>

          <div className="chat-session-list">
            {sessions.length === 0 ? (
              <p className="chat-session-empty">
                {isEnglish
                  ? 'No saved sessions yet. A title will be created automatically after the first message.'
                  : '还没有保存的对话，发送第一条消息后会自动生成标题。'}
              </p>
            ) : (
              sessions.map((session) => (
                <button
                  key={session.id}
                  type="button"
                  className={`chat-session-item ${activeSessionId === session.id ? 'active' : ''}`}
                  onClick={() => void selectSession(session.id)}
                >
                  <span className="chat-session-title">{session.title}</span>
                  <span className="chat-session-meta">
                    {session.updated_at ? new Date(session.updated_at).toLocaleString() : ''}
                  </span>
                </button>
              ))
            )}
          </div>
        </aside>

        <div className="chat-main">
          <ChatWindow
            messages={messages}
            onSendMessage={handleSendMessage}
            isLoading={isLoading}
            sources={sources}
            reasoningEnabled={reasoningEnabled}
          />

          {error && (
            <div className="error-message">
              <span>{error}</span>
              <button onClick={() => window.location.reload()}>{isEnglish ? 'Reload' : '重新加载'}</button>
            </div>
          )}
        </div>
      </div>

      <div className="chat-footer">
        <button className="clear-btn" onClick={() => void clearCurrentSession()}>
          {isEnglish ? 'Clear Current Chat' : '清空当前对话'}
        </button>
        <p className="chat-info">
          {isEnglish
            ? `Messages ${messages.length} | Loading ${isLoading ? 'Yes' : 'No'}`
            : `消息数 ${messages.length} | 加载中 ${isLoading ? '是' : '否'}`}
        </p>
      </div>
    </div>
  )
}

export default ChatPage
