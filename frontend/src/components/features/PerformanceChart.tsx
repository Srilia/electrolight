/**
 * PerformanceChart 组件 - 性能指标可视化
 * 支持柱状图和折线趋势图
 */

import { useState } from 'react'
import './PerformanceChart.css'

export interface PerformanceMetric {
  name: string
  value: number
  unit: string
  target?: number
  trend?: number[] // 趋势数据
}

interface PerformanceChartProps {
  metrics: PerformanceMetric[]
  chartType?: 'bar' | 'line' | 'both'
  showTrend?: boolean
}

export function PerformanceChart({
  metrics,
  chartType = 'bar',
  showTrend = true,
}: PerformanceChartProps) {
  const [selectedMetric, setSelectedMetric] = useState<string | null>(
    metrics[0]?.name || null
  )

  // 获取最大值用于归一化
  const maxValue = Math.max(
    ...metrics.map((m) => Math.max(m.value, m.target || 0))
  )

  // 计算百分比
  const getPercentage = (value: number) => {
    return (value / maxValue) * 100
  }

  // 获取趋势线的 SVG 路径
  const getTrendPath = (trend: number[]) => {
    if (!trend || trend.length < 2) return ''

    const width = 200
    const height = 60
    const padding = 5

    const points = trend.map((value, index) => {
      const x = (index / (trend.length - 1)) * (width - 2 * padding) + padding
      const y =
        height -
        padding -
        (value / Math.max(...trend)) * (height - 2 * padding)
      return `${x},${y}`
    })

    return `M ${points.join(' L ')}`
  }

  // 获取评级颜色
  const getGradeColor = (percentage: number): string => {
    if (percentage >= 90) return '#28a745' // 绿色（优秀）
    if (percentage >= 75) return '#1976d2' // 蓝色（良好）
    if (percentage >= 50) return '#ffc107' // 黄色（中等）
    return '#dc3545' // 红色（需改进）
  }

  // 获取评级文本
  const getGradeText = (percentage: number): string => {
    if (percentage >= 90) return '优秀'
    if (percentage >= 75) return '良好'
    if (percentage >= 50) return '中等'
    return '需改进'
  }

  return (
    <div className="performance-chart">
      {/* 标题 */}
      <div className="chart-header">
        <h3>性能指标概览</h3>
        <div className="chart-type-selector">
          <button
            className={`selector-btn ${chartType === 'bar' ? 'active' : ''}`}
            onClick={() => console.log('切换到柱状图')}
            title="柱状图"
          >
            📊
          </button>
          <button
            className={`selector-btn ${chartType === 'line' ? 'active' : ''}`}
            onClick={() => console.log('切换到折线图')}
            title="折线图"
          >
            📈
          </button>
        </div>
      </div>

      {/* 主要指标概览（柱状图） */}
      {(chartType === 'bar' || chartType === 'both') && (
        <div className="metrics-overview">
          <div className="metrics-grid">
            {metrics.map((metric) => {
              const percentage = getPercentage(metric.value)
              const gradeColor = getGradeColor(percentage)
              const gradeText = getGradeText(percentage)

              return (
                <div
                  key={metric.name}
                  className="metric-card"
                  onClick={() => setSelectedMetric(metric.name)}
                >
                  {/* 指标名称 */}
                  <div className="metric-name">
                    <span className="name">{metric.name}</span>
                    <span className="unit">({metric.unit})</span>
                  </div>

                  {/* 柱状图 */}
                  <div className="metric-bar-container">
                    <div
                      className="metric-bar"
                      style={{
                        width: `${percentage}%`,
                        backgroundColor: gradeColor,
                      }}
                    />
                    {metric.target && (
                      <div
                        className="metric-target-line"
                        style={{
                          left: `${getPercentage(metric.target)}%`,
                        }}
                        title={`目标值: ${metric.target}`}
                      />
                    )}
                  </div>

                  {/* 数值显示 */}
                  <div className="metric-values">
                    <div className="actual-value">
                      <span className="label">实际: </span>
                      <span className="value">{metric.value}</span>
                    </div>
                    {metric.target && (
                      <div className="target-value">
                        <span className="label">目标: </span>
                        <span className="value">{metric.target}</span>
                      </div>
                    )}
                  </div>

                  {/* 评级 */}
                  <div className="metric-grade">
                    <span
                      className="grade-badge"
                      style={{ backgroundColor: gradeColor }}
                    >
                      {gradeText}
                    </span>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* 趋势详情（折线图或表格） */}
      {selectedMetric && showTrend && (
        <div className="trend-detail">
          <div className="trend-header">
            <h4>{selectedMetric} 趋势分析</h4>
            <button
              className="close-trend"
              onClick={() => setSelectedMetric(null)}
              title="关闭"
            >
              ✕
            </button>
          </div>

          {/* 找到选中的指标 */}
          {metrics.map((metric) => {
            if (metric.name !== selectedMetric) return null

            return (
              <div key={metric.name} className="trend-content">
                {/* 趋势图 */}
                {metric.trend && metric.trend.length > 0 && (
                  <div className="trend-chart">
                    <div className="trend-svg-container">
                      <svg
                        width="220"
                        height="80"
                        className="trend-svg"
                        viewBox="0 0 220 80"
                      >
                        {/* 网格线 */}
                        <line
                          x1="5"
                          y1="20"
                          x2="215"
                          y2="20"
                          stroke="#e0e0e0"
                          strokeDasharray="2"
                        />
                        <line
                          x1="5"
                          y1="40"
                          x2="215"
                          y2="40"
                          stroke="#e0e0e0"
                          strokeDasharray="2"
                        />
                        <line
                          x1="5"
                          y1="60"
                          x2="215"
                          y2="60"
                          stroke="#e0e0e0"
                          strokeDasharray="2"
                        />

                        {/* 趋势线 */}
                        <path
                          d={getTrendPath(metric.trend)}
                          stroke="#1976d2"
                          strokeWidth="2"
                          fill="none"
                        />

                        {/* 数据点 */}
                        {metric.trend.map((value, index) => {
                          const trend = metric.trend ?? [value]
                          const trendLength = trend.length
                          const trendMax = Math.max(...trend)
                          const x =
                            trendLength > 1
                              ? (index / (trendLength - 1)) * 210 + 5
                              : 110
                          const y = 60 - (value / trendMax) * 50
                          return (
                            <circle
                              key={index}
                              cx={x}
                              cy={y}
                              r="3"
                              fill="#1976d2"
                            />
                          )
                        })}

                        {/* Y 轴标签 */}
                        <text
                          x="2"
                          y="70"
                          fontSize="10"
                          fill="#999"
                        >
                          0
                        </text>
                        <text
                          x="2"
                          y="25"
                          fontSize="10"
                          fill="#999"
                        >
                          {Math.max(...metric.trend)}
                        </text>
                      </svg>
                    </div>

                    {/* 趋势统计 */}
                    <div className="trend-stats">
                      <div className="stat-item">
                        <span className="stat-label">最小值:</span>
                        <span className="stat-value">
                          {Math.min(...metric.trend)}
                        </span>
                      </div>
                      <div className="stat-item">
                        <span className="stat-label">最大值:</span>
                        <span className="stat-value">
                          {Math.max(...metric.trend)}
                        </span>
                      </div>
                      <div className="stat-item">
                        <span className="stat-label">平均值:</span>
                        <span className="stat-value">
                          {(
                            metric.trend.reduce((a, b) => a + b, 0) /
                            metric.trend.length
                          ).toFixed(2)}
                        </span>
                      </div>
                      <div className="stat-item">
                        <span className="stat-label">当前:</span>
                        <span className="stat-value">{metric.value}</span>
                      </div>
                    </div>
                  </div>
                )}

                {/* 详细信息 */}
                <div className="metric-details">
                  <div className="detail-row">
                    <span className="detail-label">单位:</span>
                    <span className="detail-value">{metric.unit}</span>
                  </div>
                  {metric.target && (
                    <div className="detail-row">
                      <span className="detail-label">目标值:</span>
                      <span className="detail-value">{metric.target}</span>
                    </div>
                  )}
                  <div className="detail-row">
                    <span className="detail-label">达成率:</span>
                    <span className="detail-value">
                      {metric.target
                        ? (
                          (metric.value / metric.target) *
                          100
                        ).toFixed(0)
                        : '-'}
                      %
                    </span>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {/* 图例 */}
      <div className="chart-legend">
        <div className="legend-item">
          <div className="legend-color" style={{ backgroundColor: '#28a745' }} />
          <span>优秀 (90-100%)</span>
        </div>
        <div className="legend-item">
          <div
            className="legend-color"
            style={{ backgroundColor: '#1976d2' }}
          />
          <span>良好 (75-89%)</span>
        </div>
        <div className="legend-item">
          <div
            className="legend-color"
            style={{ backgroundColor: '#ffc107' }}
          />
          <span>中等 (50-74%)</span>
        </div>
        <div className="legend-item">
          <div className="legend-color" style={{ backgroundColor: '#dc3545' }} />
          <span>需改进 (&lt;50%)</span>
        </div>
      </div>
    </div>
  )
}

export default PerformanceChart
