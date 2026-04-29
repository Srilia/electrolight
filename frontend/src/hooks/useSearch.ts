/**
 * useSearch Hook - 搜索和检索逻辑管理
 */

import { useState, useCallback } from 'react'
import { apiClient } from '@/services/api'
import { RetrievalResult, SearchFilters } from '@/types/api'

interface UseSearchReturn {
  results: RetrievalResult[]
  isLoading: boolean
  error: string | null
  totalResults: number
  currentPage: number
  pageSize: number
  executeSearch: (filters: SearchFilters) => Promise<void>
  setPage: (page: number) => void
  nextPage: () => void
  prevPage: () => void
  clearResults: () => void
  totalPages: number
}

export function useSearch(initialPageSize: number = 10): UseSearchReturn {
  const [results, setResults] = useState<RetrievalResult[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [pageSize] = useState(initialPageSize)
  const [currentFilters, setCurrentFilters] = useState<SearchFilters | null>(
    null
  )

  // 执行搜索
  const search = useCallback(
    async (filters: SearchFilters) => {
      setPage(1)
      setError(null)
      setIsLoading(true)
      setCurrentFilters(filters)

      try {
        // 尝试先进行检索（RAG）
        const retrievalResult = await apiClient.retrieve(
          filters.query || '',
          10,
          filters
        )

        setResults(retrievalResult.results)
        setTotal(retrievalResult.results.length)
      } catch (err) {
        // 如果检索失败，降级到搜索
        try {
          const searchResult = await apiClient.search(filters)
          setResults(
            searchResult.documents.map((doc) => ({
              document_id: doc.id,
              text_preview: doc.filename || doc.title,
              source_file: doc.filename || doc.title,
            }))
          )
          setTotal(searchResult.total)
        } catch (searchErr) {
          const errorMsg =
            searchErr instanceof Error ? searchErr.message : '搜索失败'
          setError(errorMsg)
          setResults([])
          setTotal(0)
        }
      } finally {
        setIsLoading(false)
      }
    },
    []
  )

  // 更改页码
  const handleSetPage = useCallback(
    (newPage: number) => {
      setPage(newPage)
      if (currentFilters) {
        search({ ...currentFilters, page: newPage })
      }
    },
    [currentFilters, search]
  )

  const nextPage = useCallback(() => {
    if (page < Math.ceil(total / pageSize)) {
      handleSetPage(page + 1)
    }
  }, [handleSetPage, page, pageSize, total])

  const prevPage = useCallback(() => {
    if (page > 1) {
      handleSetPage(page - 1)
    }
  }, [handleSetPage, page])

  // 清空结果
  const clearResults = useCallback(() => {
    setResults([])
    setTotal(0)
    setPage(1)
    setError(null)
    setCurrentFilters(null)
  }, [])

  return {
    results,
    isLoading,
    error,
    totalResults: total,
    currentPage: page,
    pageSize,
    executeSearch: search,
    setPage: handleSetPage,
    nextPage,
    prevPage,
    clearResults,
    totalPages: Math.ceil(total / pageSize),
  }
}

export default useSearch
