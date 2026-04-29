import { useState, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { SearchFilters, RetrievalResult } from '@/types/api'
import { useSearch } from '@/hooks/useSearch'
import { useI18n } from '@/i18n'
import SearchBox from '@/components/features/SearchBox'
import ResultList from '@/components/features/ResultList'
import './SearchPage.css'

function SearchPage() {
  const navigate = useNavigate()
  const { dict } = useI18n()
  const text = dict.search
  const [selectedResult, setSelectedResult] = useState<RetrievalResult | undefined>(undefined)
  const [error, setError] = useState<string>('')

  const {
    results,
    isLoading,
    error: searchError,
    currentPage,
    totalResults,
    executeSearch,
    nextPage,
    prevPage,
  } = useSearch()

  const handleSearch = useCallback(
    async (filters: SearchFilters) => {
      try {
        setError('')
        setSelectedResult(undefined)
        await executeSearch(filters)
      } catch (err) {
        setError(err instanceof Error ? err.message : text.searchFailed)
      }
    },
    [executeSearch, text.searchFailed]
  )

  const handleSelectResult = (result: RetrievalResult) => {
    setSelectedResult(result)
  }

  return (
    <div className="search-page">
      <div className="search-container">
        <div className="search-header">
          <h1>{text.title}</h1>
          <p>{text.subtitle}</p>
        </div>

        <SearchBox onSearch={handleSearch} isLoading={isLoading} />

        {(error || searchError) && (
          <div className="error-message">
            <span className="error-icon">!</span>
            <span>{error || searchError}</span>
            <button className="close-error" onClick={() => setError('')}>
              ×
            </button>
          </div>
        )}

        {results.length > 0 || isLoading ? (
          <div className="results-section">
            <ResultList
              results={results}
              total={totalResults}
              page={currentPage}
              pageSize={10}
              onPageChange={(page) => {
                if (page > currentPage) nextPage()
                else prevPage()
              }}
              onSelectResult={handleSelectResult}
              isLoading={isLoading}
            />
          </div>
        ) : null}

        {selectedResult && (
          <div className="detail-panel">
            <div className="detail-header">
              <h2>{text.details}</h2>
              <button className="close-detail" onClick={() => setSelectedResult(undefined)}>
                ×
              </button>
            </div>

            <div className="detail-content">
              <div className="detail-section">
                <h3>{text.sourceFile}</h3>
                <p>{selectedResult.source_file}</p>
              </div>

              {selectedResult.text_preview && (
                <div className="detail-section">
                  <h3>{text.preview}</h3>
                  <p>{selectedResult.text_preview}</p>
                </div>
              )}

              <div className="detail-section">
                <h3>{text.score}</h3>
                <div className="score-details">
                  <div className="score-item">
                    <span>{text.score}</span>
                    <span className="score-value">
                      {((selectedResult.hybrid_score || 0) * 100).toFixed(0)}%
                    </span>
                  </div>
                  {selectedResult.vector_score ? (
                    <div className="score-item">
                      <span>Vector</span>
                      <span>{selectedResult.vector_score.toFixed(3)}</span>
                    </div>
                  ) : null}
                  {selectedResult.keyword_score ? (
                    <div className="score-item">
                      <span>Keyword</span>
                      <span>{selectedResult.keyword_score.toFixed(3)}</span>
                    </div>
                  ) : null}
                </div>
              </div>

              {selectedResult.page_num ? (
                <div className="detail-section">
                  <h3>{text.page}</h3>
                  <p>{selectedResult.page_num}</p>
                </div>
              ) : null}

              <div className="detail-actions">
                <button className="action-btn primary" onClick={() => navigate(`/document/${selectedResult.document_id}`)}>
                  {text.openDoc}
                </button>
                <button
                  className="action-btn"
                  onClick={() => {
                    navigator.clipboard.writeText(selectedResult.text_preview || selectedResult.source_file)
                  }}
                >
                  {text.copy}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default SearchPage
