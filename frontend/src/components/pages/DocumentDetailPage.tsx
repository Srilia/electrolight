import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { apiClient, toAbsoluteApiUrl } from '@/services/api'
import { Document, FormulaRecord } from '@/types/api'
import MetadataDisplay from '@/components/features/MetadataDisplay'
import FormulaList from '@/components/features/FormulaList'
import './DocumentDetailPage.css'

function DocumentDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [document, setDocument] = useState<Document | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const fetchDocument = async () => {
      if (!id) return
      try {
        setLoading(true)
        const doc = await apiClient.getDocument(id)
        setDocument(doc)
      } catch (err) {
        setError(err instanceof Error ? err.message : '加载文献失败')
      } finally {
        setLoading(false)
      }
    }

    void fetchDocument()
  }, [id])

  const formulations = useMemo<FormulaRecord[]>(() => {
    if (!document) return []
    return document.analysis?.formulations || []
  }, [document])

  const pdfUrl = toAbsoluteApiUrl(document?.pdf_url || (id ? `/api/documents/${id}/pdf` : ''))

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1)
      return
    }
    navigate('/formulations')
  }

  if (loading) {
    return (
      <div className="document-detail-page loading">
        <div className="loading-spinner"></div>
        <p>加载中...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="document-detail-page error">
        <h2>出错了</h2>
        <p>{error}</p>
      </div>
    )
  }

  if (!document) {
    return (
      <div className="document-detail-page not-found">
        <h2>未找到文献</h2>
        <p>请返回上一级后重新选择文献。</p>
      </div>
    )
  }

  return (
    <div className="document-detail-page">
      <div className="detail-page-toolbar">
        <button type="button" className="back-link-btn" onClick={handleBack}>
          返回上一级
        </button>
      </div>

      <div className="detail-container">
        <div className="preview-section">
          <div className="pdf-viewer-shell">
            <div className="pdf-viewer-toolbar">
              <div className="pdf-viewer-title">{document.title}</div>
              <a
                className="pdf-open-link"
                href={pdfUrl}
                target="_blank"
                rel="noreferrer"
              >
                打开 PDF
              </a>
            </div>
            <iframe
              className="pdf-viewer-frame"
              title={`${document.title} PDF`}
              src={pdfUrl}
            />
          </div>
        </div>

        <div className="metadata-section">
          <MetadataDisplay document={document} />
        </div>
      </div>

      <div className="citation-section">
        <h3>已归档电解质记录</h3>
        <FormulaList
          formulations={formulations}
          emptyMessage="当前来源下还没有可展示的电解质记录。"
        />
      </div>

      <div className="related-section">
        <h3>相关文献</h3>
        <div className="related-list">
          <p className="placeholder">相关文献推荐功能暂未开放。</p>
        </div>
      </div>
    </div>
  )
}

export default DocumentDetailPage
