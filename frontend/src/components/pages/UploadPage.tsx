import { useEffect, useState } from 'react'
import PDFUploader from '@/components/features/PDFUploader'
import { apiClient } from '@/services/api'
import { useI18n } from '@/i18n'
import { AppSettings } from '@/types/api'
import './UploadPage.css'

function UploadPage() {
  const { dict } = useI18n()
  const text = dict.upload
  const [successCount, setSuccessCount] = useState(0)
  const [lastFileName, setLastFileName] = useState('')
  const [isUploading, setIsUploading] = useState(false)
  const [isClearing, setIsClearing] = useState(false)
  const [error, setError] = useState('')
  const [settings, setSettings] = useState<AppSettings | null>(null)

  useEffect(() => {
    let active = true
    const loadSettings = async () => {
      try {
        const nextSettings = await apiClient.getSettings()
        if (active) setSettings(nextSettings)
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load settings')
      }
    }
    void loadSettings()
    return () => {
      active = false
    }
  }, [])

  const handleUpload = async (filename: string) => {
    setError('')
    setIsUploading(false)
    setSuccessCount((prev) => prev + 1)
    setLastFileName(filename)
  }

  const handleError = (errorMsg: string) => {
    setIsUploading(false)
    setError(errorMsg)
  }

  const handleClearLibrary = async () => {
    if (!window.confirm(text.clearConfirm1)) return
    if (!window.confirm(text.clearConfirm2)) return

    try {
      setIsClearing(true)
      setError('')
      const result = await apiClient.clearLibrary()
      setSuccessCount(0)
      setLastFileName('')
      window.alert(
        text.clearResult
          .replace('{documents}', String(result.removed_documents))
          .replace('{files}', String(result.removed_files))
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear library')
    } finally {
      setIsClearing(false)
    }
  }

  return (
    <div className="upload-page page">
      <div className="upload-header">
        <div>
          <h1>{text.title}</h1>
          <p>{text.subtitle}</p>
        </div>
        <button type="button" className="select-btn" onClick={handleClearLibrary} disabled={isClearing}>
          {isClearing ? text.clearing : text.clear}
        </button>
      </div>

      <div className="mode-panel">
        <div className="mode-panel-header">
          <div>
            <h2>{text.modeTitle}</h2>
            <p>{text.modeDesc}</p>
          </div>
          <span className={`mode-availability ${settings?.external_ai_available ? 'ready' : 'disabled'}`}>
            {settings?.external_ai_available ? text.available : text.unavailable}
          </span>
        </div>

        <div className="mode-grid">
          <label className="mode-card active">
            <input type="radio" checked readOnly />
            <div>
              <strong>{text.modeName}</strong>
              <p>{text.modeText}</p>
            </div>
          </label>
        </div>

        <p className="mode-hint">{text.currentMode}</p>
      </div>

      {error ? (
        <div className="error-alert">
          <strong>Error:</strong> {error}
        </div>
      ) : null}

      {lastFileName ? (
        <div className="success-alert">
          <strong>OK:</strong> {text.uploadDone.replace('{filename}', lastFileName)}
        </div>
      ) : null}

      <PDFUploader
        onUploadStart={() => {
          setError('')
          setIsUploading(true)
        }}
        onUpload={handleUpload}
        onError={handleError}
        maxSize={48}
      />

      <div className="upload-stats">
        <div className="stat-item">
          <span className="stat-label">{text.uploaded}</span>
          <span className="stat-value">{successCount}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">{text.status}</span>
          <span className="stat-value small">{isUploading ? text.uploading : text.ready}</span>
        </div>
        <div className="stat-item">
          <span className="stat-label">{text.modeTitle}</span>
          <span className="stat-value small">{text.modeName}</span>
        </div>
      </div>

      <div className="upload-tips">
        <h3>{text.tips}</h3>
        <ul>
          {text.tipItems.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </div>
    </div>
  )
}

export default UploadPage
