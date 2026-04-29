import React, { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ChatMessage, RetrievalResult } from '@/types/api'
import { apiClient } from '@/services/api'
import { useAppStore } from '@/store/appStore'
import './ChatWindow.css'

interface ChatWindowProps {
  messages: ChatMessage[]
  onSendMessage: (message: string) => void
  isLoading?: boolean
  sources?: RetrievalResult[]
  reasoningEnabled?: boolean
}

function getSourceTitle(source: RetrievalResult): string {
  const layer = String(source.metadata?.layer || source.metadata?.kind || '').trim()
  const electrolyteName = source.metadata?.electrolyte_system
  if (layer === 'electrolyte' && typeof electrolyteName === 'string' && electrolyteName.trim()) {
    return electrolyteName.trim()
  }

  const metadataTitle = source.metadata?.title
  const sectionTitle = source.metadata?.section_title
  if (layer === 'section' && typeof metadataTitle === 'string' && metadataTitle.trim()) {
    const suffix =
      typeof sectionTitle === 'string' && sectionTitle.trim()
        ? ` · ${sectionTitle.trim()}`
        : ' · 相关章节'
    return `${metadataTitle.trim()}${suffix}`
  }

  if (typeof metadataTitle === 'string' && metadataTitle.trim()) {
    return metadataTitle.trim()
  }

  const raw = source.source_file || '未命名来源'
  const withoutExtension = raw.replace(/\.pdf$/i, '')
  const withoutUuidPrefix = withoutExtension.replace(
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_/i,
    ''
  )
  return withoutUuidPrefix.trim() || raw
}

function getSourceActionLabel(source: RetrievalResult): string {
  const layer = String(source.metadata?.layer || source.metadata?.kind || '').trim()
  if (layer === 'electrolyte') return '查看电解质'
  if (layer === 'section') return '查看段落'
  return '查看文献'
}

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = []
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*)/g
  let lastIndex = 0
  let match: RegExpExecArray | null

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    if (token.startsWith('**') && token.endsWith('**')) {
      nodes.push(<strong key={`${match.index}-strong`}>{token.slice(2, -2)}</strong>)
    } else if (token.startsWith('*') && token.endsWith('*')) {
      nodes.push(<em key={`${match.index}-em`}>{token.slice(1, -1)}</em>)
    }
    lastIndex = match.index + token.length
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex))
  }

  return nodes
}

function renderMarkdown(content: string): React.ReactNode {
  const lines = content.replace(/\r/g, '').split('\n')
  const elements: React.ReactNode[] = []
  let listBuffer: string[] = []

  const flushList = (keyPrefix: string) => {
    if (!listBuffer.length) return
    elements.push(
      <ol key={`${keyPrefix}-list`} className="message-markdown-list">
        {listBuffer.map((item, idx) => (
          <li key={`${keyPrefix}-item-${idx}`}>{renderInlineMarkdown(item)}</li>
        ))}
      </ol>
    )
    listBuffer = []
  }

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim()
    if (!line) {
      flushList(`line-${index}`)
      return
    }

    const orderedMatch = line.match(/^\d+\.\s+(.*)$/)
    if (orderedMatch) {
      listBuffer.push(orderedMatch[1])
      return
    }

    flushList(`line-${index}`)

    if (line.startsWith('### ')) {
      elements.push(
        <h4 key={`line-${index}`} className="message-markdown-h3">
          {renderInlineMarkdown(line.slice(4))}
        </h4>
      )
      return
    }

    if (line.startsWith('## ')) {
      elements.push(
        <h3 key={`line-${index}`} className="message-markdown-h2">
          {renderInlineMarkdown(line.slice(3))}
        </h3>
      )
      return
    }

    if (line.startsWith('# ')) {
      elements.push(
        <h2 key={`line-${index}`} className="message-markdown-h1">
          {renderInlineMarkdown(line.slice(2))}
        </h2>
      )
      return
    }

    elements.push(
      <p key={`line-${index}`} className="message-markdown-paragraph">
        {renderInlineMarkdown(line)}
      </p>
    )
  })

  flushList('final')
  return elements
}

export function ChatWindow({
  messages,
  onSendMessage,
  isLoading = false,
  sources = [],
  reasoningEnabled = false,
}: ChatWindowProps) {
  const settings = useAppStore((state) => state.settings)
  const setSettings = useAppStore((state) => state.setSettings)
  const [input, setInput] = useState('')
  const messagesContainerRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const shouldAutoScrollRef = useRef(true)
  const previousMessageCountRef = useRef(0)
  const previousLastMessageRef = useRef('')

  useEffect(() => {
    if (settings) return
    let active = true
    const loadSettings = async () => {
      try {
        const nextSettings = await apiClient.getSettings()
        if (active) {
          setSettings(nextSettings)
        }
      } catch {
        // Ignore UI settings bootstrap errors here to avoid blocking chat usage.
      }
    }
    void loadSettings()
    return () => {
      active = false
    }
  }, [setSettings, settings])

  useEffect(() => {
    const container = messagesContainerRef.current
    if (!container || messages.length === 0) {
      previousMessageCountRef.current = messages.length
      previousLastMessageRef.current = messages[messages.length - 1]?.content || ''
      return
    }

    const lastMessage = messages[messages.length - 1]
    const lastContent = lastMessage?.content || ''
    const messageCountChanged = messages.length !== previousMessageCountRef.current
    const lastContentChanged = lastContent !== previousLastMessageRef.current

    const behavior: ScrollBehavior =
      messageCountChanged ? 'smooth' : isLoading && lastContentChanged ? 'auto' : 'auto'

    if (shouldAutoScrollRef.current || (messageCountChanged && lastMessage?.role === 'user')) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior,
      })
    }

    previousMessageCountRef.current = messages.length
    previousLastMessageRef.current = lastContent
  }, [isLoading, messages])

  const handleMessagesScroll = () => {
    const container = messagesContainerRef.current
    if (!container) return
    const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight
    shouldAutoScrollRef.current = distanceFromBottom < 120
  }

  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value)
    e.target.style.height = 'auto'
    e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`
  }

  const handleSend = () => {
    if (input.trim() && !isLoading) {
      shouldAutoScrollRef.current = true
      onSendMessage(input.trim())
      setInput('')
      if (inputRef.current) {
        inputRef.current.style.height = 'auto'
      }
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="chat-window">
      <div ref={messagesContainerRef} className="messages-container" onScroll={handleMessagesScroll}>
        {messages.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">Chat</div>
            <h3>开始对话</h3>
            <p>直接提问温度、循环、材料体系、全电池结构或性能筛选条件即可。</p>
          </div>
        ) : (
          <div className="messages-list">
            {messages.map((message) => (
              <div key={message.id} className={`message-wrapper ${message.role}`}>
                <div className={`message ${message.role}`}>
                  <div className="message-content">{renderMarkdown(message.content)}</div>

                  {message.role === 'assistant' && message.agent_plan && settings?.show_agent_debug && (
                    <details className="agent-plan-panel">
                      <summary className="agent-plan-summary">Agent 调试信息</summary>
                      <div className="agent-plan-body">
                        <div className="agent-plan-row">
                          <span className="agent-plan-label">模式</span>
                          <span>{message.agent_plan.mode}</span>
                        </div>
                        <div className="agent-plan-row">
                          <span className="agent-plan-label">策略</span>
                          <span>{message.agent_plan.answer_strategy || '通用'}</span>
                        </div>
                        <div className="agent-plan-row">
                          <span className="agent-plan-label">问题类型</span>
                          <span>{message.agent_plan.question_type || '未知'}</span>
                        </div>
                        <div className="agent-plan-row">
                          <span className="agent-plan-label">是否检索</span>
                          <span>{message.agent_plan.needs_retrieval ? '是' : '否'}</span>
                        </div>
                        {!!message.agent_plan.query_variants?.length && (
                          <div className="agent-plan-section">
                            <div className="agent-plan-label">检索改写</div>
                            <div className="agent-plan-tags">
                              {message.agent_plan.query_variants.map((variant, idx) => (
                                <span key={`${variant}-${idx}`} className="agent-plan-tag">
                                  {variant}
                                </span>
                              ))}
                            </div>
                          </div>
                        )}
                        {!!message.agent_plan.features && (
                          <div className="agent-plan-section">
                            <div className="agent-plan-label">提取特征</div>
                            <div className="agent-plan-feature-grid">
                              {Object.entries(message.agent_plan.features).map(([key, values]) =>
                                values && values.length > 0 ? (
                                  <div key={key} className="agent-plan-feature">
                                    <strong>{key}</strong>
                                    <span>{values.join(', ')}</span>
                                  </div>
                                ) : null
                              )}
                            </div>
                          </div>
                        )}
                        {!!message.agent_plan.retrieval_plan && (
                          <div className="agent-plan-section">
                            <div className="agent-plan-label">检索计划</div>
                            <div className="agent-plan-feature-grid">
                              {!!message.agent_plan.retrieval_plan.primary_layers?.length && (
                                <div className="agent-plan-feature">
                                  <strong>主检索层</strong>
                                  <span>{message.agent_plan.retrieval_plan.primary_layers.join(', ')}</span>
                                </div>
                              )}
                              <div className="agent-plan-feature">
                                <strong>允许细节检索</strong>
                                <span>{message.agent_plan.retrieval_plan.allow_detail ? '是' : '否'}</span>
                              </div>
                              {!!message.agent_plan.retrieval_plan.detail_layers?.length && (
                                <div className="agent-plan-feature">
                                  <strong>细节层</strong>
                                  <span>{message.agent_plan.retrieval_plan.detail_layers.join(', ')}</span>
                                </div>
                              )}
                              {!!message.agent_plan.retrieval_plan.paper_scope?.length && (
                                <div className="agent-plan-feature">
                                  <strong>文献范围</strong>
                                  <span>{message.agent_plan.retrieval_plan.paper_scope.join(', ')}</span>
                                </div>
                              )}
                              {!!message.agent_plan.retrieval_plan.electrolyte_scope?.length && (
                                <div className="agent-plan-feature">
                                  <strong>电解质范围</strong>
                                  <span>{message.agent_plan.retrieval_plan.electrolyte_scope.join(', ')}</span>
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    </details>
                  )}

                  {message.role === 'assistant' &&
                    message.source_documents &&
                    message.source_documents.length > 0 && (
                      <div className="message-sources">
                        <div className="sources-title">引用来源</div>
                        <ul className="sources-list">
                          {message.source_documents.map((doc, idx) => (
                            <li key={idx} className="source-item">
                              <span className="source-num">[{idx + 1}]</span>
                              <span className="source-file">{getSourceTitle(doc)}</span>
                              {doc.page_num ? <span className="source-page">第 {doc.page_num} 页</span> : null}
                              {doc.hybrid_score !== undefined ? (
                                <span className="source-score">相关度 {(doc.hybrid_score * 100).toFixed(0)}%</span>
                              ) : null}
                              {doc.document_id ? (
                                <Link className="source-link" to={`/document/${doc.document_id}`}>
                                  {getSourceActionLabel(doc)}
                                </Link>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                  <div className="message-time">
                    {new Date(message.timestamp).toLocaleTimeString('zh-CN', {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {sources.length > 0 && (
        <div className="relevant-sources">
          <div className="sources-title">相关文献</div>
          <div className="sources-grid">
            {sources.slice(0, 3).map((source, idx) => (
              <div key={idx} className="source-card">
                <div className="source-card-header">
                  <span className="source-rank">#{idx + 1}</span>
                  <span className="source-score">{(source.hybrid_score || 0).toFixed(2)}</span>
                </div>
                <div className="source-card-body">
                  <p className="source-preview">{source.text_preview}</p>
                  <p className="source-file-name">{getSourceTitle(source)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="input-area">
        <div className="input-toolbar">
          <span className={`reasoning-indicator ${reasoningEnabled ? 'enabled' : ''}`}>
            {reasoningEnabled ? '推理模式已开启' : '推理模式已关闭'}
          </span>
        </div>
        <textarea
          ref={inputRef}
          className="message-input"
          placeholder="输入你的问题... Shift+Enter 换行，Enter 发送"
          value={input}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          disabled={isLoading}
          rows={1}
        />

        <button
          className="send-btn"
          onClick={handleSend}
          disabled={!input.trim() || isLoading}
          title="发送消息"
        >
          {isLoading ? '发送中...' : '发送'}
        </button>
      </div>
    </div>
  )
}

export default ChatWindow
