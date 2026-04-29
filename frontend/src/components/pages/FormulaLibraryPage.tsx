import { useEffect, useMemo, useState } from 'react'
import { apiClient } from '@/services/api'
import { Document, FormulaRecord } from '@/types/api'
import FormulaList from '@/components/features/FormulaList'
import './FormulaLibraryPage.css'

type SortMode = 'added_desc' | 'added_asc' | 'published_desc' | 'published_asc'
type DocumentTab = 'electrolytes' | 'sections'

type RelatedSection = NonNullable<FormulaRecord['related_sections']>[number]

interface DocumentGroup {
  id: string
  title: string
  doi?: string
  uploadDate?: string
  publicationYear?: number | null
  summary?: string
  paperEvaluation?: string
  researchObjective?: string
  formulations: FormulaRecord[]
  keywords: string[]
  sections: RelatedSection[]
}

function toDisplayText(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) {
    return value.map((item) => toDisplayText(item)).filter(Boolean).join(', ')
  }
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>
    return (
      toDisplayText(record.electrolyte_system) ||
      toDisplayText(record.name) ||
      toDisplayText(record.title) ||
      toDisplayText(record.label) ||
      toDisplayText(record.text) ||
      ''
    )
  }
  return ''
}

function extractPublicationYear(...values: Array<string | undefined>): number | null {
  for (const value of values) {
    if (!value) continue
    const match = value.match(/\b(19|20)\d{2}\b/)
    if (match) return Number(match[0])
  }
  return null
}

function normalizeKeyword(value: string): string {
  return value.trim().toLowerCase()
}

function collectSections(formulations: FormulaRecord[]): RelatedSection[] {
  const sectionMap = new Map<string, RelatedSection>()
  formulations.forEach((formula) => {
    ;(formula.related_sections || []).forEach((section, index) => {
      const key =
        toDisplayText(section.section_id) ||
        `${toDisplayText(section.section_type)}-${toDisplayText(section.section_title)}-${index}`
      if (!key || sectionMap.has(key)) return
      sectionMap.set(key, section)
    })
  })
  return Array.from(sectionMap.values())
}

function buildDocumentGroups(documents: Document[], formulations: FormulaRecord[]): DocumentGroup[] {
  const documentMap = new Map(documents.map((doc) => [doc.id, doc]))
  const groupMap = new Map<string, DocumentGroup>()

  formulations.forEach((formula) => {
    const documentId =
      toDisplayText(formula.document_id) ||
      toDisplayText(formula.document_title) ||
      toDisplayText(formula.source_file) ||
      `group-${groupMap.size + 1}`
    const document = formula.document_id ? documentMap.get(toDisplayText(formula.document_id)) : undefined
    const title =
      toDisplayText(formula.document_title) ||
      toDisplayText(document?.title) ||
      toDisplayText(formula.source_file) ||
      '未命名文献'

    const existing = groupMap.get(documentId)
    if (existing) {
      existing.formulations.push(formula)
      existing.sections = collectSections(existing.formulations)
      return
    }

    const publicationYear = extractPublicationYear(
      title,
      formula.source_file,
      document?.title,
      document?.filename
    )

    const keywordParts = [
      title,
      toDisplayText(formula.doi),
      toDisplayText(document?.metadata?.summary),
      toDisplayText(document?.metadata?.research_objective),
      ...(document?.keywords || []),
      ...((formula.lithium_salt || []).map((item) => toDisplayText(item))),
      ...((formula.solvents || []).map((item) => toDisplayText(item))),
      ...((formula.additives || []).map((item) => toDisplayText(item))),
      toDisplayText(formula.electrolyte_system),
      toDisplayText(formula.electrolyte_type),
    ]
      .filter(Boolean)
      .map((item) => normalizeKeyword(toDisplayText(item)))

    groupMap.set(documentId, {
      id: documentId,
      title: toDisplayText(title) || '未命名文献',
      doi: toDisplayText(formula.doi) || toDisplayText(document?.metadata?.doi),
      uploadDate: document?.upload_date,
      publicationYear,
      summary: toDisplayText(document?.metadata?.summary),
      paperEvaluation: toDisplayText(formula.paper_evaluation),
      researchObjective: toDisplayText(document?.metadata?.research_objective),
      formulations: [formula],
      keywords: Array.from(new Set(keywordParts)),
      sections: collectSections([formula]),
    })
  })

  return Array.from(groupMap.values())
}

function getSectionLabel(section: RelatedSection, index: number) {
  const title = toDisplayText(section?.section_title)
  const type = toDisplayText(section?.section_type)
  if (title && type) return `${type}: ${title}`
  return title || type || `章节 ${index + 1}`
}

function sortGroups(groups: DocumentGroup[], sortMode: SortMode): DocumentGroup[] {
  const sorted = [...groups]
  sorted.sort((a, b) => {
    if (sortMode === 'added_desc' || sortMode === 'added_asc') {
      const aTime = a.uploadDate ? new Date(a.uploadDate).getTime() : 0
      const bTime = b.uploadDate ? new Date(b.uploadDate).getTime() : 0
      return sortMode === 'added_desc' ? bTime - aTime : aTime - bTime
    }

    const aYear = a.publicationYear ?? 0
    const bYear = b.publicationYear ?? 0
    if (aYear !== bYear) {
      return sortMode === 'published_desc' ? bYear - aYear : aYear - bYear
    }

    const aTime = a.uploadDate ? new Date(a.uploadDate).getTime() : 0
    const bTime = b.uploadDate ? new Date(b.uploadDate).getTime() : 0
    return bTime - aTime
  })
  return sorted
}

async function fetchLibraryData() {
  const allDocuments: Document[] = []
  let documentPage = 1
  let documentTotal = 0
  do {
    const documentResult = await apiClient.getDocuments(documentPage, 100)
    allDocuments.push(...documentResult.documents)
    documentTotal = documentResult.total
    documentPage += 1
  } while (allDocuments.length < documentTotal)

  const allFormulations: FormulaRecord[] = []
  let formulationPage = 1
  let formulationTotal = 0
  do {
    const formulaResult = await apiClient.getFormulations('', formulationPage, 100)
    allFormulations.push(...formulaResult.formulations)
    formulationTotal = formulaResult.total
    formulationPage += 1
  } while (allFormulations.length < formulationTotal)

  return { allDocuments, allFormulations }
}

function FormulaLibraryPage() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [formulations, setFormulations] = useState<FormulaRecord[]>([])
  const [expandedDocumentId, setExpandedDocumentId] = useState<string>('')
  const [activeDocumentTab, setActiveDocumentTab] = useState<DocumentTab>('electrolytes')
  const [sortMode, setSortMode] = useState<SortMode>('added_desc')
  const [keyword, setKeyword] = useState('')
  const [loading, setLoading] = useState(true)
  const [deletingDocumentId, setDeletingDocumentId] = useState('')
  const [error, setError] = useState('')

  const reloadLibrary = async () => {
    try {
      setLoading(true)
      const { allDocuments, allFormulations } = await fetchLibraryData()
      setDocuments(allDocuments)
      setFormulations(allFormulations)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : '获取文献库失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void reloadLibrary()
  }, [])

  const handleDeleteDocument = async (group: DocumentGroup) => {
    if (deletingDocumentId) return
    const title = toDisplayText(group.title) || '未命名文献'
    const firstConfirm = window.confirm(`确定要删除这篇文献吗？\n\n${title}`)
    if (!firstConfirm) return

    const secondConfirm = window.confirm(
      `请再次确认：删除后，这篇文献的 PDF、文献信息和归档电解质都会被移除。\n\n${title}`
    )
    if (!secondConfirm) return

    try {
      setDeletingDocumentId(group.id)
      setError('')
      await apiClient.deleteDocument(group.id)
      if (expandedDocumentId === group.id) {
        setExpandedDocumentId('')
      }
      await reloadLibrary()
    } catch (err) {
      setError(err instanceof Error ? err.message : '删除文献失败')
    } finally {
      setDeletingDocumentId('')
    }
  }

  const groups = useMemo(() => buildDocumentGroups(documents, formulations), [documents, formulations])

  const visibleGroups = useMemo(() => {
    const normalizedKeyword = normalizeKeyword(keyword)
    const filtered = normalizedKeyword
      ? groups.filter((group) => group.keywords.some((item) => item.includes(normalizedKeyword)))
      : groups
    return sortGroups(filtered, sortMode)
  }, [groups, keyword, sortMode])

  useEffect(() => {
    if (!visibleGroups.length) {
      setExpandedDocumentId('')
      return
    }
    if (!expandedDocumentId || !visibleGroups.some((group) => group.id === expandedDocumentId)) {
      setExpandedDocumentId(visibleGroups[0].id)
      setActiveDocumentTab('electrolytes')
    }
  }, [visibleGroups, expandedDocumentId])

  return (
    <div className="formula-library-page">
      <div className="formula-library-header">
        <h1>已入库文献库</h1>
        <p>先按文献浏览，再展开查看该文献下归档的电解质记录与章节摘要。</p>
      </div>

      <div className="formula-library-toolbar">
        <label className="formula-toolbar-field">
          <span>关键词筛选</span>
          <input
            type="text"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="输入文献标题、DOI、材料、盐、溶剂等关键词"
          />
        </label>

        <label className="formula-toolbar-field formula-toolbar-select">
          <span>排序方式</span>
          <select value={sortMode} onChange={(e) => setSortMode(e.target.value as SortMode)}>
            <option value="added_desc">按添加时间：最新优先</option>
            <option value="added_asc">按添加时间：最早优先</option>
            <option value="published_desc">按发表时间：最新优先</option>
            <option value="published_asc">按发表时间：最早优先</option>
          </select>
        </label>
      </div>

      {loading ? <p>加载中...</p> : null}
      {error ? <p className="formula-library-error">{error}</p> : null}

      {!loading && !error ? (
        <div className="formula-document-list">
          {!visibleGroups.length ? (
            <p className="formula-library-empty">当前没有符合筛选条件的文献。</p>
          ) : (
            visibleGroups.map((group) => {
              const expanded = expandedDocumentId === group.id

              return (
                <section className={`formula-document-card ${expanded ? 'expanded' : ''}`} key={group.id}>
                  <button
                    type="button"
                    className="formula-document-toggle"
                    onClick={() => {
                      setExpandedDocumentId(expanded ? '' : group.id)
                      if (!expanded) {
                        setActiveDocumentTab('electrolytes')
                      }
                    }}
                  >
                    <div className="formula-document-main">
                      <h2>{toDisplayText(group.title) || '未命名文献'}</h2>
                      <div className="formula-document-meta">
                        <span>电解质数 {group.formulations.length}</span>
                        {group.uploadDate ? (
                          <span>添加时间 {new Date(group.uploadDate).toLocaleDateString('zh-CN')}</span>
                        ) : null}
                        {group.publicationYear ? <span>发表时间 {group.publicationYear}</span> : null}
                        {toDisplayText(group.doi) ? <span>DOI {toDisplayText(group.doi)}</span> : null}
                      </div>
                      {toDisplayText(group.summary) ? <p>{toDisplayText(group.summary)}</p> : null}
                    </div>
                    <span className="formula-document-arrow">{expanded ? '收起' : '展开'}</span>
                  </button>

                  {expanded ? (
                    <div className="formula-document-children">
                      <div className="formula-document-tabs">
                        <button
                          type="button"
                          className={`formula-document-tab ${activeDocumentTab === 'electrolytes' ? 'active' : ''}`}
                          onClick={() => setActiveDocumentTab('electrolytes')}
                        >
                          文献信息与电解质
                        </button>
                        <button
                          type="button"
                          className={`formula-document-tab ${activeDocumentTab === 'sections' ? 'active' : ''}`}
                          onClick={() => setActiveDocumentTab('sections')}
                        >
                          章节摘要
                        </button>
                      </div>

                      {activeDocumentTab === 'electrolytes' ? (
                        <div className="formula-document-panel">
                          <div className="formula-document-summary-card">
                            <div className="formula-document-summary-meta">
                              {toDisplayText(group.doi) ? <p>DOI: {toDisplayText(group.doi)}</p> : null}
                              {group.publicationYear ? <p>发表时间: {group.publicationYear}</p> : null}
                              {group.uploadDate ? (
                                <p>添加时间: {new Date(group.uploadDate).toLocaleDateString('zh-CN')}</p>
                              ) : null}
                            </div>

                            {toDisplayText(group.researchObjective) ? (
                              <div className="formula-document-summary-block">
                                <strong>研究目标</strong>
                                <p>{toDisplayText(group.researchObjective)}</p>
                              </div>
                            ) : null}

                            {toDisplayText(group.summary) ? (
                              <div className="formula-document-summary-block">
                                <strong>文献摘要</strong>
                                <p>{toDisplayText(group.summary)}</p>
                              </div>
                            ) : null}

                            {toDisplayText(group.paperEvaluation) ? (
                              <div className="formula-document-summary-block">
                                <strong>文献评价</strong>
                                <p>{toDisplayText(group.paperEvaluation)}</p>
                              </div>
                            ) : null}
                          </div>

                          <FormulaList
                            formulations={group.formulations}
                            onDeleteDocument={() => void handleDeleteDocument(group)}
                            deletingDocumentId={deletingDocumentId}
                          />
                        </div>
                      ) : (
                        <div className="formula-document-panel">
                          {group.sections.length ? (
                            <div className="formula-section-list">
                              {group.sections.map((section, sectionIndex) => (
                                <article
                                  className="formula-section-card"
                                  key={toDisplayText(section.section_id) || `${group.id}-section-${sectionIndex}`}
                                >
                                  <h3>{getSectionLabel(section, sectionIndex)}</h3>
                                  {toDisplayText(section.section_summary) ? (
                                    <p>{toDisplayText(section.section_summary)}</p>
                                  ) : null}
                                </article>
                              ))}
                            </div>
                          ) : (
                            <p className="formula-library-empty">当前文献还没有可展示的章节摘要。</p>
                          )}
                        </div>
                      )}
                    </div>
                  ) : null}
                </section>
              )
            })
          )}
        </div>
      ) : null}
    </div>
  )
}

export default FormulaLibraryPage
