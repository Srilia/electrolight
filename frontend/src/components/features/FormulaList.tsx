import { Link } from 'react-router-dom'
import { FormulaRecord } from '@/types/api'
import './FormulaList.css'

interface FormulaListProps {
  formulations: FormulaRecord[]
  emptyMessage?: string
  showDocumentTitle?: boolean
  onDeleteDocument?: (documentId: string) => void
  deletingDocumentId?: string
}

type RelatedSection = NonNullable<FormulaRecord['related_sections']>[number]

function toDisplayText(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) {
    return value.map((item) => toDisplayText(item)).filter(Boolean).join(', ')
  }
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>
    const preferred = [
      record.electrolyte_system,
      record.name,
      record.title,
      record.label,
      record.text,
      record.value,
    ]
      .map((item) => toDisplayText(item))
      .find(Boolean)
    if (preferred) return preferred

    if (record.cell_info && typeof record.cell_info === 'object') {
      const cellInfo = record.cell_info as Record<string, unknown>
      return [
        toDisplayText(cellInfo.cell_type),
        toDisplayText(cellInfo.cathode),
        toDisplayText(cellInfo.anode),
      ]
        .filter(Boolean)
        .join(' | ')
    }
    return ''
  }
  return ''
}

function formatMetric(metric: Record<string, any>) {
  const value = metric.value !== undefined && metric.value !== null ? `${metric.value}${metric.unit || ''}` : ''
  const temperature =
    metric.temperature !== undefined && metric.temperature !== null ? ` | ${metric.temperature} C` : ''
  const cycles = metric.cycle_number ? ` | ${metric.cycle_number} cycles` : ''
  return `${metric.metric_type || 'metric'}: ${value}${temperature}${cycles}`.trim()
}

function getSectionLabel(section: RelatedSection, index: number) {
  const title = toDisplayText(section?.section_title)
  const type = toDisplayText(section?.section_type)
  if (title && type) return `${type}: ${title}`
  return title || type || `Section ${index + 1}`
}

function FormulaList({
  formulations,
  emptyMessage = '当前还没有已归档的电解质记录。',
  showDocumentTitle = false,
  onDeleteDocument,
  deletingDocumentId = '',
}: FormulaListProps) {
  if (!formulations.length) {
    return <p className="formula-empty">{emptyMessage}</p>
  }

  return (
    <div className="formula-list">
      {formulations.map((formula, index) => (
        <article className="formula-card" key={`${formula.document_id || 'doc'}-${index}`}>
          <div className="formula-card-header">
            <div>
              <h4>{toDisplayText(formula.electrolyte_system) || '未命名电解质'}</h4>
              {toDisplayText(formula.electrolyte_type) ? (
                <p className="formula-document">类型：{toDisplayText(formula.electrolyte_type)}</p>
              ) : null}
            </div>
            {formula.page_num ? <span>p.{formula.page_num}</span> : null}
          </div>

          {showDocumentTitle && toDisplayText(formula.document_title) ? (
            <p className="formula-document">{toDisplayText(formula.document_title)}</p>
          ) : null}

          {toDisplayText(formula.doi) ? (
            <p className="formula-document">DOI: {toDisplayText(formula.doi)}</p>
          ) : null}

          <div className="formula-tags">
            {(formula.lithium_salt || []).map((item, idx) => {
              const text = toDisplayText(item)
              if (!text) return null
              return (
                <span className="formula-tag formula-tag-salt" key={`salt-${idx}-${text}`}>
                  {text}
                </span>
              )
            })}
            {(formula.solvents || []).map((item, idx) => {
              const text = toDisplayText(item)
              if (!text) return null
              return (
                <span className="formula-tag" key={`solvent-${idx}-${text}`}>
                  {text}
                </span>
              )
            })}
            {(formula.additives || []).map((item, idx) => {
              const text = toDisplayText(item)
              if (!text) return null
              return (
                <span className="formula-tag formula-tag-additive" key={`additive-${idx}-${text}`}>
                  {text}
                </span>
              )
            })}
            {(formula.ratios || []).map((item, idx) => {
              const text = toDisplayText(item)
              if (!text) return null
              return (
                <span className="formula-tag formula-tag-ratio" key={`ratio-${idx}-${text}`}>
                  {text}
                </span>
              )
            })}
          </div>

          {formula.electrolyte_performance?.length ? (
            <div className="formula-metrics">
              <strong>电解质性能</strong>
              {formula.electrolyte_performance.map((metric, metricIndex) => (
                <p key={`ep-${metricIndex}`} className="formula-evidence">
                  {formatMetric(metric)}
                </p>
              ))}
            </div>
          ) : null}

          {formula.full_cell_performance?.length ? (
            <div className="formula-metrics">
              <strong>全电池性能</strong>
              {formula.full_cell_performance.map((metric, metricIndex) => (
                <p key={`fp-${metricIndex}`} className="formula-evidence">
                  {formatMetric(metric)}
                </p>
              ))}
            </div>
          ) : null}

          {formula.electrolyte_summary ? (
            <div className="formula-metrics">
              <strong>电解质摘要</strong>
              <p className="formula-evidence">{toDisplayText(formula.electrolyte_summary)}</p>
            </div>
          ) : null}

          {formula.paper_evaluation ? (
            <div className="formula-metrics">
              <strong>文献评价</strong>
              <p className="formula-evidence">{toDisplayText(formula.paper_evaluation)}</p>
            </div>
          ) : null}

          {formula.additional_details?.length ? (
            <div className="formula-metrics">
              <strong>补充细节</strong>
              {formula.additional_details.map((detail, detailIndex) => (
                <p key={`detail-${detailIndex}`} className="formula-evidence">
                  {toDisplayText(detail)}
                </p>
              ))}
            </div>
          ) : null}

          {formula.related_sections?.length ? (
            <div className="formula-metrics">
              <strong>相关章节摘要</strong>
              {formula.related_sections.map((section, sectionIndex) => (
                <div key={`section-${section.section_id || sectionIndex}`} className="formula-evidence">
                  <strong>{getSectionLabel(section, sectionIndex)}</strong>
                  {toDisplayText(section.section_summary) ? (
                    <p className="formula-evidence">{toDisplayText(section.section_summary)}</p>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}

          {toDisplayText(formula.evaluation) ? (
            <p className="formula-evidence">{toDisplayText(formula.evaluation)}</p>
          ) : null}
          {toDisplayText(formula.evidence) ? (
            <p className="formula-evidence">{toDisplayText(formula.evidence)}</p>
          ) : null}

          {formula.document_id ? (
            <div className="formula-actions">
              <Link to={`/document/${formula.document_id}`} className="formula-link">
                查看文献详情
              </Link>
              {onDeleteDocument ? (
                <button
                  type="button"
                  className="formula-delete-link"
                  onClick={() => onDeleteDocument(formula.document_id!)}
                  disabled={deletingDocumentId === formula.document_id}
                >
                  {deletingDocumentId === formula.document_id ? '删除中...' : '删除这篇文献'}
                </button>
              ) : null}
            </div>
          ) : null}
        </article>
      ))}
    </div>
  )
}

export default FormulaList
