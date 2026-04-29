/**
 * useUpload Hook - 文件上传逻辑管理
 */

import { useState, useCallback } from 'react'
import { apiClient } from '@/services/api'
import { UploadResponse } from '@/types/api'

interface UseUploadReturn {
  upload: (file: File) => Promise<UploadResponse>
  progress: number
  isUploading: boolean
  error: string | null
  reset: () => void
}

export function useUpload(): UseUploadReturn {
  const [progress, setProgress] = useState(0)
  const [isUploading, setIsUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const upload = useCallback(async (file: File): Promise<UploadResponse> => {
    setIsUploading(true)
    setError(null)
    setProgress(0)

    try {
      // 验证文件
      if (file.type !== 'application/pdf') {
        throw new Error('仅支持 PDF 文件')
      }

      if (file.size > 50 * 1024 * 1024) {
        throw new Error('文件大小不能超过 50MB')
      }

      // 模拟进度
      const progressInterval = setInterval(() => {
        setProgress((prev) => Math.min(prev + Math.random() * 30, 90))
      }, 500)

      // 调用上传 API
      const response = await apiClient.uploadFile(file)

      clearInterval(progressInterval)
      setProgress(100)

      return response
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : '上传失败'
      setError(errorMsg)
      throw err
    } finally {
      setIsUploading(false)
    }
  }, [])

  const reset = useCallback(() => {
    setProgress(0)
    setError(null)
  }, [])

  return {
    upload,
    progress,
    isUploading,
    error,
    reset,
  }
}

export default useUpload
