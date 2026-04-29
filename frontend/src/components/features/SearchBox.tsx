import React, { useState } from 'react'
import { SearchFilters } from '@/types/api'
import './SearchBox.css'

interface SearchBoxProps {
  onSearch: (filters: SearchFilters) => void
  isLoading?: boolean
}

export function SearchBox({ onSearch, isLoading = false }: SearchBoxProps) {
  const [query, setQuery] = useState('')
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [filters, setFilters] = useState<Partial<SearchFilters>>({
    material_type: '',
    performance_level: '',
    date_from: '',
    date_to: '',
  })

  const handleSearch = () => {
    if (query.trim()) {
      onSearch({
        query,
        ...filters,
      })
    }
  }

  const handleKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter' && !isLoading) {
      handleSearch()
    }
  }

  const updateFilter = (key: keyof typeof filters, value: string) => {
    setFilters({
      ...filters,
      [key]: value,
    })
  }

  const clearFilters = () => {
    setFilters({
      material_type: '',
      performance_level: '',
      date_from: '',
      date_to: '',
    })
  }

  return (
    <div className="search-box">
      <div className="search-input-group">
        <input
          type="text"
          className="search-input"
          placeholder="搜索文献标题、关键词、作者..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyPress={handleKeyPress}
          disabled={isLoading}
        />

        <button className="search-btn" onClick={handleSearch} disabled={isLoading || !query.trim()}>
          {isLoading ? '搜索中...' : '搜索'}
        </button>

        <button
          className="advanced-toggle"
          onClick={() => setShowAdvanced(!showAdvanced)}
          title="显示高级搜索选项"
        >
          {showAdvanced ? '隐藏高级' : '高级搜索'}
        </button>
      </div>

      {showAdvanced ? (
        <div className="advanced-filters">
          <div className="filter-group">
            <label htmlFor="material">材料体系</label>
            <select
              id="material"
              value={filters.material_type || ''}
              onChange={(e) => updateFilter('material_type', e.target.value)}
              disabled={isLoading}
            >
              <option value="">-- 全部 --</option>
              <option value="nmc">NMC 正极</option>
              <option value="lfo">LFO 正极</option>
              <option value="ncm">NCM 正极</option>
              <option value="graphite">石墨负极</option>
              <option value="silicon">硅负极</option>
              <option value="lithium-metal">锂金属负极</option>
              <option value="solid-electrolyte">固态电解质</option>
            </select>
          </div>

          <div className="filter-group">
            <label htmlFor="performance">性能等级</label>
            <select
              id="performance"
              value={filters.performance_level || ''}
              onChange={(e) => updateFilter('performance_level', e.target.value)}
              disabled={isLoading}
            >
              <option value="">-- 全部 --</option>
              <option value="low">低能量密度 (&lt;150 Wh/kg)</option>
              <option value="medium">中能量密度 (150-250 Wh/kg)</option>
              <option value="high">高能量密度 (&gt;250 Wh/kg)</option>
              <option value="prototype">原型阶段</option>
              <option value="commercial">商业化</option>
            </select>
          </div>

          <div className="filter-row">
            <div className="filter-group">
              <label htmlFor="date-from">发表日期从</label>
              <input
                id="date-from"
                type="date"
                value={filters.date_from || ''}
                onChange={(e) => updateFilter('date_from', e.target.value)}
                disabled={isLoading}
              />
            </div>

            <div className="filter-group">
              <label htmlFor="date-to">发表日期到</label>
              <input
                id="date-to"
                type="date"
                value={filters.date_to || ''}
                onChange={(e) => updateFilter('date_to', e.target.value)}
                disabled={isLoading}
              />
            </div>
          </div>

          <div className="filter-actions">
            <button className="clear-filters-btn" onClick={clearFilters} disabled={isLoading}>
              清空条件
            </button>
            <button className="apply-filters-btn" onClick={handleSearch} disabled={isLoading || !query.trim()}>
              应用搜索
            </button>
          </div>
        </div>
      ) : null}

      <div className="search-tips">
        <span className="tips-icon">提示</span>
        <span>可以使用高级搜索筛选材料类型、性能等级和发表日期，以获得更精确的结果。</span>
      </div>
    </div>
  )
}

export default SearchBox
