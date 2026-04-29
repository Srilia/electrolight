import React, { useCallback, useRef, useState } from 'react'
import { apiClient } from '@/services/api'
import './PDFUploader.css'

interface PDFUploaderProps {
  onUploadStart?: () => void
  onUpload?: (filename: string) => void
  onError?: (error: string) => void
  maxSize?: number
}

interface FileInfo {
  name: string
  size: number
  progress: number
  status: 'pending' | 'uploading' | 'success' | 'error'
  error?: string
}

export function PDFUploader({
  onUploadStart,
  onUpload,
  onError,
  maxSize = 50,
}: PDFUploaderProps) {
  const [files, setFiles] = useState<FileInfo[]>([])
  const [isDragging, setIsDragging] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const validateFile = (file: File): string | null => {
    if (file.type !== 'application/pdf') {
      return '仅支持 PDF 文件'
    }

    const sizeMB = file.size / (1024 * 1024)
    if (sizeMB > maxSize) {
      return `文件大小不能超过 ${maxSize}MB（当前 ${sizeMB.toFixed(2)}MB）`
    }

    return null
  }

  const uploadFile = async (file: File) => {
    const validationError = validateFile(file)
    const fileInfo: FileInfo = {
      name: file.name,
      size: file.size,
      progress: 0,
      status: validationError ? 'error' : 'uploading',
      error: validationError || undefined,
    }

    setFiles((prev) => [...prev, fileInfo])

    if (validationError) {
      onError?.(validationError)
      return
    }

    onUploadStart?.()

    try {
      const response = await apiClient.uploadFile(file)
      setFiles((prev) =>
        prev.map((item) =>
          item.name === file.name
            ? { ...item, status: 'success', progress: 100 }
            : item
        )
      )
      onUpload?.(response.filename)
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : '上传失败'
      setFiles((prev) =>
        prev.map((item) =>
          item.name === file.name
            ? { ...item, status: 'error', error: errorMsg }
            : item
        )
      )
      onError?.(errorMsg)
    }
  }

  const handleDragEnter = useCallback((event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(true)
  }, [])

  const handleDragLeave = useCallback((event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
  }, [])

  const handleDrop = useCallback((event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    event.stopPropagation()
    setIsDragging(false)
    Array.from(event.dataTransfer.files).forEach((file) => void uploadFile(file))
  }, [])

  const handleFileSelect = (event: React.ChangeEvent<HTMLInputElement>) => {
    if (!event.target.files) return
    Array.from(event.target.files).forEach((file) => void uploadFile(file))
  }

  return (
    <div className="pdf-uploader">
      <div
        className={`upload-area ${isDragging ? 'dragging' : ''}`}
        onDragEnter={handleDragEnter}
        onDragLeave={handleDragLeave}
        onDragOver={(event) => event.preventDefault()}
        onDrop={handleDrop}
      >
        <div className="upload-icon">PDF</div>
        <h3>拖拽 PDF 文件到这里</h3>
        <p>或者点击下方按钮选择文件</p>
        <p className="file-info">支持最大 {maxSize}MB 的 PDF 文件</p>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf"
          multiple
          onChange={handleFileSelect}
          className="file-input"
        />

        <button
          type="button"
          className="select-btn"
          onClick={() => fileInputRef.current?.click()}
        >
          选择文件
        </button>
      </div>

      {files.length ? (
        <div className="upload-history">
          <div className="history-header">
            <h3>上传记录</h3>
            <button className="clear-btn" onClick={() => setFiles([])}>
              清空
            </button>
          </div>

          <ul className="file-list">
            {files.map((file) => (
              <li key={`${file.name}-${file.status}`} className={`file-item ${file.status}`}>
                <div className="file-icon">
                  {file.status === 'success' ? 'OK' : null}
                  {file.status === 'error' ? '!' : null}
                  {file.status === 'uploading' ? '...' : null}
                  {file.status === 'pending' ? '-' : null}
                </div>

                <div className="file-details">
                  <div className="file-name" title={file.name}>
                    {file.name}
                  </div>
                  <div className="file-size">{(file.size / 1024 / 1024).toFixed(2)} MB</div>
                  {file.error ? <div className="file-error">{file.error}</div> : null}
                </div>

                {file.status === 'uploading' ? (
                  <div className="progress-bar">
                    <div className="progress-fill" style={{ width: `${file.progress}%` }} />
                  </div>
                ) : null}

                {file.status === 'success' ? (
                  <span className="status-badge success">上传成功</span>
                ) : null}
              </li>
            ))}
          </ul>

          <div className="upload-stats">
            <span>
              总计: {files.length} 个文件 | 成功: {files.filter((item) => item.status === 'success').length} |
              失败: {files.filter((item) => item.status === 'error').length}
            </span>
          </div>
        </div>
      ) : null}
    </div>
  )
}

export default PDFUploader
