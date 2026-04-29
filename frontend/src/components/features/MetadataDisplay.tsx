import { useEffect, useMemo, useState } from 'react'
import { AnalysisVariant, Document } from '@/types/api'
import './MetadataDisplay.css'

type DetailPanel = 'basic' | 'electrolyte' | 'performance' | 'cell' | 'keywords'

interface MetadataDisplayProps {
  document: Document
  source?: 'merged' | 'ai'
  onClose?: () => void
}

function getVariant(document: Document, source: 'merged' | 'ai'): AnalysisVariant {
  if (source === 'ai') {
    return document.analysis_variants?.ai || {}
  }
  return {
    electrolyte: document.analysis?.electrolyte,
    battery_structure: document.analysis?.battery_structure,
    performance_metrics: document.analysis?.performance_metrics,
    formulations: document.analysis?.formulations,
    summary: document.metadata?.summary,
    paper_type: document.metadata?.paper_type,
    research_objective: document.metadata?.research_objective,
    electrolyte_evidence: document.metadata?.electrolyte_evidence,
    formulation_summary: document.metadata?.formulation_summary,
  }
}

const PANEL_OPTIONS: Array<{ key: DetailPanel; label: string }> = [
  { key: 'basic', label: '基本信息' },
  { key: 'electrolyte', label: '电解质' },
  { key: 'performance', label: '性能' },
  { key: 'cell', label: '电池' },
  { key: 'keywords', label: '关键词' },
]

function formatMetric(metric: Record<string, any>) {
  const parts = [
    metric.metric_type || 'metric',
    metric.value !== undefined && metric.value !== null ? `${metric.value}${metric.unit || ''}` : '',
    metric.temperature !== undefined && metric.temperature !== null ? `${metric.temperature} C` : '',
    metric.current_density ? `${metric.current_density}` : '',
    metric.cycle_number ? `${metric.cycle_number} cycles` : '',
    metric.condition ? `${metric.condition}` : '',
    metric.page_num ? `p.${metric.page_num}` : '',
  ].filter(Boolean)
  return parts.join(' | ')
}

function dedupeMetrics(metrics: Array<Record<string, any>>) {
  const seen = new Set<string>()
  return metrics.filter((metric) => {
    const signature = JSON.stringify({
      metric_type: metric.metric_type || '',
      value: metric.value ?? '',
      unit: metric.unit || '',
      temperature: metric.temperature ?? '',
      current_density: metric.current_density || '',
      cycle_number: metric.cycle_number ?? '',
      condition: metric.condition || '',
      page_num: metric.page_num ?? '',
    })
    if (seen.has(signature)) return false
    seen.add(signature)
    return true
  })
}

function getCellLabel(structure: Record<string, any> | undefined, fallbackIndex: number) {
  const cellInfo = (structure?.cell_info || {}) as Record<string, any>
  const cathode = structure?.electrodes?.cathode || cellInfo.cathode || ''
  const anode = structure?.electrodes?.anode || cellInfo.anode || ''
  const cellType = cellInfo.cell_type || ''
  const pair = [cathode, anode].filter(Boolean).join(' / ')
  return pair || cellType || `电池 ${fallbackIndex + 1}`
}

export function MetadataDisplay({ document, source = 'merged', onClose }: MetadataDisplayProps) {
  const [activePanel, setActivePanel] = useState<DetailPanel>('basic')
  const [activeCellIndex, setActiveCellIndex] = useState(0)
  const variant = getVariant(document, source)
  const electrolyte = variant.electrolyte
  const evidence = variant.electrolyte_evidence || []
  const topicKeywords = document.metadata?.topic_keywords || []
  const materialsKeywords = document.metadata?.materials_keywords || []
  const fallbackKeywords = document.keywords || []
  const formulations = variant.formulations || []

  const electrolyteMetrics = useMemo(
    () =>
      dedupeMetrics(
        formulations.flatMap((formula) => formula.electrolyte_performance || [])
      ),
    [formulations]
  )

  const cellRecords = useMemo(
    () =>
      formulations
        .flatMap((formula, formulaIndex) => {
          const explicitCellRecords =
            formula.cell_records?.map((cellRecord, cellIndex) => ({
              id: `${formula.document_id || document.id}-cell-${formulaIndex}-${cellIndex}`,
              label:
                cellRecord.label ||
                getCellLabel(cellRecord.battery_structure as Record<string, any> | undefined, cellIndex),
              structure: (cellRecord.battery_structure || {}) as Record<string, any>,
              metrics: dedupeMetrics(cellRecord.full_cell_performance || []),
              electrolyteSystem: formula.electrolyte_system || '',
            })) || []

          if (explicitCellRecords.length) {
            return explicitCellRecords
          }

          return [{
            id: `${formula.document_id || document.id}-cell-${formulaIndex}`,
            label: getCellLabel(formula.battery_structure as Record<string, any> | undefined, formulaIndex),
            structure: (formula.battery_structure || {}) as Record<string, any>,
            metrics: dedupeMetrics(formula.full_cell_performance || []),
            electrolyteSystem: formula.electrolyte_system || '',
          }]
        })
        .filter((record) => Object.keys(record.structure).length > 0 || record.metrics.length > 0),
    [document.id, formulations]
  )

  useEffect(() => {
    if (activeCellIndex >= cellRecords.length) {
      setActiveCellIndex(0)
    }
  }, [activeCellIndex, cellRecords.length])

  const activeCell = cellRecords[activeCellIndex]

  return (
    <div className="metadata-display">
      <div className="metadata-header">
        <div>
          <h2>文献详情</h2>
        </div>
        {onClose ? (
            <button className="close-btn" onClick={onClose} title="关闭">
            x
          </button>
        ) : null}
      </div>

      <div className="detail-panel-tabs">
        {PANEL_OPTIONS.map((panel) => (
          <button
            key={panel.key}
            type="button"
            className={`detail-panel-tab ${activePanel === panel.key ? 'active' : ''}`}
            onClick={() => setActivePanel(panel.key)}
          >
            {panel.label}
          </button>
        ))}
      </div>

      <div className="metadata-content">
        {activePanel === 'basic' ? (
          <div className="metadata-section">
            <div className="section-header">
              <span className="section-title">基本信息</span>
            </div>
            <div className="section-body">
              <div className="info-row">
                  <span className="info-label">标题</span>
                <span className="info-value">{document.title}</span>
              </div>
              {document.metadata?.doi ? (
                <div className="info-row">
                  <span className="info-label">DOI</span>
                  <span className="info-value">{document.metadata.doi}</span>
                </div>
              ) : null}
              {document.upload_date ? (
                <div className="info-row">
                  <span className="info-label">上传时间</span>
                  <span className="info-value">{new Date(document.upload_date).toLocaleString()}</span>
                </div>
              ) : null}
              {document.page_count ? (
                <div className="info-row">
                  <span className="info-label">页数</span>
                  <span className="info-value">{document.page_count}</span>
                </div>
              ) : null}
              {variant.paper_type ? (
                <div className="info-row">
                  <span className="info-label">文献类型</span>
                  <span className="info-value">{variant.paper_type}</span>
                </div>
              ) : null}
              {variant.research_objective ? (
                <div className="info-row">
                  <span className="info-label">研究目标</span>
                  <span className="info-value">{variant.research_objective}</span>
                </div>
              ) : null}
              {variant.summary ? (
                <div className="info-row">
                  <span className="info-label">摘要</span>
                  <span className="info-value">{variant.summary}</span>
                </div>
              ) : null}
            </div>
          </div>
        ) : null}

        {activePanel === 'electrolyte' ? (
          <div className="metadata-section">
            <div className="section-header">
              <span className="section-title">电解质</span>
            </div>
            <div className="section-body">
              <div className="info-row">
                  <span className="info-label">体系</span>
                  <span className="info-value">{electrolyte?.electrolyte_system || '暂未提取'}</span>
              </div>
              {variant.formulation_summary ? (
                <div className="info-row">
                    <span className="info-label">电解质记录</span>
                  <span className="info-value">{variant.formulation_summary}</span>
                </div>
              ) : null}
              {evidence.length ? (
                <div className="material-grid">
                  {evidence.map((item, idx) => (
                    <div className="material-item" key={`${source}-evidence-${idx}`}>
                      <span className="material-label">证据 {idx + 1}</span>
                      <span className="material-value">{item}</span>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          </div>
        ) : null}

        {activePanel === 'performance' ? (
          <div className="metadata-section">
            <div className="section-header">
              <span className="section-title">电解质性能</span>
            </div>
            <div className="section-body">
              {electrolyteMetrics.length ? (
                <div className="material-grid">
                  {electrolyteMetrics.map((metric, idx) => (
                    <div className="material-item" key={`${source}-metric-${idx}`}>
                      <span className="material-label">{metric.metric_type || 'metric'}</span>
                      <span className="material-value">{formatMetric(metric)}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="placeholder">当前文献还没有可展示的电解质性能数据。</p>
              )}
            </div>
          </div>
        ) : null}

        {activePanel === 'cell' ? (
          <div className="metadata-section">
            <div className="section-header">
              <span className="section-title">电池结果</span>
            </div>
            <div className="section-body">
              {cellRecords.length ? (
                <>
                  <div className="detail-panel-tabs">
                    {cellRecords.map((cell, idx) => (
                      <button
                        key={cell.id}
                        type="button"
                        className={`detail-panel-tab ${activeCellIndex === idx ? 'active' : ''}`}
                        onClick={() => setActiveCellIndex(idx)}
                      >
                        {cell.label}
                      </button>
                    ))}
                  </div>
                  {activeCell ? (
                    <>
                      <div className="battery-structure">
                        <div className="structure-item">
                          <span className="structure-label">电池类型</span>
                          <span className="structure-value">{activeCell.structure?.cell_info?.cell_type || '未知'}</span>
                        </div>
                        <div className="structure-item">
                          <span className="structure-label">Cathode</span>
                          <span className="structure-value">{activeCell.structure?.electrodes?.cathode || activeCell.structure?.cell_info?.cathode || '未知'}</span>
                        </div>
                        <div className="structure-item">
                          <span className="structure-label">Anode</span>
                          <span className="structure-value">{activeCell.structure?.electrodes?.anode || activeCell.structure?.cell_info?.anode || '未知'}</span>
                        </div>
                        <div className="structure-item">
                          <span className="structure-label">Separator</span>
                          <span className="structure-value">{activeCell.structure?.separator?.material || activeCell.structure?.cell_info?.separator || '未知'}</span>
                        </div>
                        <div className="structure-item">
                          <span className="structure-label">电解质</span>
                          <span className="structure-value">{activeCell.structure?.cell_info?.electrolyte || activeCell.electrolyteSystem || electrolyte?.electrolyte_system || '未知'}</span>
                        </div>
                      </div>
                      {activeCell.metrics.length ? (
                        <div className="material-grid">
                          {activeCell.metrics.map((metric, idx) => (
                            <div className="material-item" key={`${activeCell.id}-metric-${idx}`}>
                              <span className="material-label">{metric.metric_type || 'metric'}</span>
                              <span className="material-value">{formatMetric(metric)}</span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="placeholder">当前电池还没有可展示的全电池性能数据。</p>
                      )}
                    </>
                  ) : null}
                </>
              ) : (
                <p className="placeholder">当前文献还没有可展示的电池结果。</p>
              )}
            </div>
          </div>
        ) : null}

        {activePanel === 'keywords' ? (
          <div className="metadata-section">
            <div className="section-header">
              <span className="section-title">关键词</span>
            </div>
            <div className="section-body">
              {topicKeywords.length ? (
                <>
                  <div className="info-row">
                      <span className="info-label">研究主题</span>
                  </div>
                  <div className="keywords-container">
                    {topicKeywords.map((keyword, idx) => (
                      <span key={`topic-${idx}`} className="keyword-badge">
                        {keyword}
                      </span>
                    ))}
                  </div>
                </>
              ) : null}
              {materialsKeywords.length ? (
                <>
                  <div className="info-row">
                      <span className="info-label">材料体系</span>
                  </div>
                  <div className="keywords-container">
                    {materialsKeywords.map((keyword, idx) => (
                      <span key={`material-${idx}`} className="keyword-badge">
                        {keyword}
                      </span>
                    ))}
                  </div>
                </>
              ) : null}
              {!topicKeywords.length && !materialsKeywords.length ? (
                <div className="keywords-container">
                  {fallbackKeywords.map((keyword, idx) => (
                    <span key={idx} className="keyword-badge">
                      {keyword}
                    </span>
                  ))}
                </div>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    </div>
  )
}

export default MetadataDisplay
