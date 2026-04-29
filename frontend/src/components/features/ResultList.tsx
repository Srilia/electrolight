import { useState } from 'react'
import { RetrievalResult } from '@/types/api'
import './ResultList.css'

interface ResultListProps {
  results: RetrievalResult[]
  total: number
  page: number
  pageSize: number
  onPageChange: (page: number) => void
  onSelectResult?: (result: RetrievalResult) => void
  isLoading?: boolean
}

interface SortConfig {
  field: 'relevance' | 'date'
  order: 'asc' | 'desc'
}

export function ResultList({
  results,
  total,
  page,
  pageSize,
  onPageChange,
  onSelectResult,
  isLoading = false,
}: ResultListProps) {
  const [sortConfig, setSortConfig] = useState<SortConfig>({
    field: 'relevance',
    order: 'desc',
  })
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())

  const totalPages = Math.ceil(total / pageSize)
  const startIndex = (page - 1) * pageSize + 1
  const endIndex = Math.min(page * pageSize, total)

  const sortedResults = [...results].sort((a, b) => {
    let aVal: number
    let bVal: number

    if (sortConfig.field === 'relevance') {
      aVal = a.hybrid_score || 0
      bVal = b.hybrid_score || 0
    } else {
      aVal = 0
      bVal = 0
    }

    return sortConfig.order === 'desc' ? bVal - aVal : aVal - bVal
  })

  const handleSort = (field: SortConfig['field']) => {
    setSortConfig((prev) => ({
      field,
      order: prev.field === field && prev.order === 'desc' ? 'asc' : 'desc',
    }))
  }

  const handleSelectAll = () => {
    if (selectedIds.size === results.length) {
      setSelectedIds(new Set())
    } else {
      setSelectedIds(new Set(results.map((r) => r.document_id)))
    }
  }

  const handleSelect = (id: string) => {
    const next = new Set(selectedIds)
    if (next.has(id)) {
      next.delete(id)
    } else {
      next.add(id)
    }
    setSelectedIds(next)
  }

  const handleExport = () => {
    const selectedResults = results.filter((r) => selectedIds.has(r.document_id))
    const text = selectedResults
      .map(
        (r, idx) =>
          `[${idx + 1}] ${r.source_file}\n相关度 ${(r.hybrid_score || 0).toFixed(2)}\n${r.text_preview || ''}\n`
      )
      .join('\n---\n\n')

    const blob = new Blob([text], { type: 'text/plain' })
    const url = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `search_results_${Date.now()}.txt`
    link.click()
    window.URL.revokeObjectURL(url)
  }

  if (isLoading) {
    return (
      <div className="result-list loading">
        <div className="loading-spinner"></div>
        <p>加载中...</p>
      </div>
    )
  }

  if (results.length === 0) {
    return (
      <div className="result-list empty">
        <div className="empty-icon">文献</div>
        <h3>未找到结果</h3>
        <p>请尝试调整搜索条件或更换关键词。</p>
      </div>
    )
  }

  return (
    <div className="result-list">
      <div className="results-toolbar">
        <div className="result-count">
          找到 <strong>{total}</strong> 条结果（显示 <strong>{startIndex}-{endIndex}</strong>）
        </div>

        <div className="toolbar-actions">
          {selectedIds.size > 0 ? (
            <>
              <span className="selected-count">已选择 {selectedIds.size} 条</span>
              <button className="export-btn" onClick={handleExport} title="导出选中的结果">
                导出
              </button>
              <button className="clear-selection-btn" onClick={() => setSelectedIds(new Set())}>
                清除选择
              </button>
            </>
          ) : null}

          <div className="sort-control">
            <label htmlFor="sort-select">排序</label>
            <select
              id="sort-select"
              value={sortConfig.field}
              onChange={(e) => handleSort(e.target.value as SortConfig['field'])}
            >
              <option value="relevance">相关度</option>
              <option value="date">发布日期</option>
            </select>
            <button
              className="sort-order-btn"
              onClick={() =>
                setSortConfig((prev) => ({
                  ...prev,
                  order: prev.order === 'desc' ? 'asc' : 'desc',
                }))
              }
              title={sortConfig.order === 'desc' ? '降序' : '升序'}
            >
              {sortConfig.order === 'desc' ? '↓' : '↑'}
            </button>
          </div>
        </div>
      </div>

      <div className="results-container">
        <div className="result-item header">
          <div className="result-checkbox">
            <input
              type="checkbox"
              checked={selectedIds.size === results.length && results.length > 0}
              onChange={handleSelectAll}
              title="全选"
            />
          </div>
          <div className="result-title">文献标题</div>
          <div className="result-score">相关度</div>
        </div>

        {sortedResults.map((result, index) => (
          <div
            key={result.document_id}
            className="result-item"
            onClick={() => onSelectResult?.(result)}
          >
            <div className="result-checkbox">
              <input
                type="checkbox"
                checked={selectedIds.has(result.document_id)}
                onChange={() => handleSelect(result.document_id)}
                onClick={(e) => e.stopPropagation()}
              />
            </div>

            <div className="result-content">
              <div className="result-rank">#{startIndex + index}</div>
              <div className="result-title">{result.source_file}</div>
              <div className="result-preview">{result.text_preview || '（无预览内容）'}</div>
              <div className="result-meta">
                {result.page_num ? <span className="meta-page">页码：{result.page_num}</span> : null}
                {result.vector_score ? (
                  <span className="meta-vector">向量：{result.vector_score.toFixed(2)}</span>
                ) : null}
                {result.keyword_score ? (
                  <span className="meta-keyword">关键词：{result.keyword_score.toFixed(2)}</span>
                ) : null}
              </div>
            </div>

            <div className="result-score">
              {result.hybrid_score ? (
                <>
                  <div className="score-value">{(result.hybrid_score * 100).toFixed(0)}%</div>
                  <div className="score-bar">
                    <div
                      className="score-bar-fill"
                      style={{ width: `${(result.hybrid_score || 0) * 100}%` }}
                    ></div>
                  </div>
                </>
              ) : (
                '-'
              )}
            </div>
          </div>
        ))}
      </div>

      {totalPages > 1 ? (
        <div className="pagination">
          <button className="pagination-btn" onClick={() => onPageChange(page - 1)} disabled={page === 1}>
            上一页
          </button>

          <div className="page-info">
            <span>第 {page} / {totalPages} 页</span>
            <select
              className="page-size-select"
              value={pageSize}
              onChange={() => {
                onPageChange(1)
              }}
            >
              <option value="10">10 条/页</option>
              <option value="20">20 条/页</option>
              <option value="50">50 条/页</option>
            </select>
          </div>

          <button
            className="pagination-btn"
            onClick={() => onPageChange(page + 1)}
            disabled={page === totalPages}
          >
            下一页
          </button>
        </div>
      ) : null}
    </div>
  )
}

export default ResultList
