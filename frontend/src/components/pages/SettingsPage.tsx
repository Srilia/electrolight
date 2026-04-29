import { useEffect, useMemo, useState } from 'react'
import { apiClient } from '@/services/api'
import { useI18n } from '@/i18n'
import { useAppStore } from '@/store/appStore'
import { AppSettings, DeepSeekModelScale } from '@/types/api'
import './SettingsPage.css'

const MODEL_SCALE_OPTIONS: Array<{
  value: DeepSeekModelScale
  title: string
  descriptionZh: string
  descriptionEn: string
}> = [
  {
    value: 'flash',
    title: 'V4 Flash',
    descriptionZh: '默认推荐，响应更快，成本更低，适合日常入库和问答。',
    descriptionEn: 'Recommended by default. Faster and cheaper for everyday ingestion and chat.',
  },
  {
    value: 'pro',
    title: 'V4 Pro',
    descriptionZh: '更强的分析与生成能力，适合更复杂的全文理解。',
    descriptionEn: 'Stronger reasoning and generation for harder full-text understanding tasks.',
  },
]

function SettingsPage() {
  const { dict, isEnglish } = useI18n()
  const text = dict.settings
  const savedSettings = useAppStore((state) => state.settings)
  const setSavedSettings = useAppStore((state) => state.setSettings)
  const [settings, setSettings] = useState<AppSettings | null>(savedSettings)
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [loading, setLoading] = useState(!savedSettings)
  const [savingToggle, setSavingToggle] = useState(false)
  const [savingKey, setSavingKey] = useState(false)
  const [savingModelScale, setSavingModelScale] = useState(false)
  const currentModelScale: DeepSeekModelScale = settings?.deepseek_model_scale ?? 'flash'

  useEffect(() => {
    let active = true
    const loadSettings = async () => {
      try {
        setLoading(true)
        const nextSettings = await apiClient.getSettings()
        if (!active) return
        setSettings(nextSettings)
        setSavedSettings(nextSettings)
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load settings')
      } finally {
        if (active) setLoading(false)
      }
    }
    void loadSettings()
    return () => {
      active = false
    }
  }, [setSavedSettings])

  const aiStatusText = useMemo(() => {
    if (!settings) return isEnglish ? 'Loading' : '加载中'
    if (settings.deepseek_api_key_configured) {
      return settings.using_manual_deepseek_api_key
        ? `${isEnglish ? 'Manual key configured: ' : '已配置手动 Key：'}${settings.deepseek_api_key_masked || ''}`
        : `${isEnglish ? 'Using environment key: ' : '使用环境变量 Key：'}${settings.deepseek_api_key_masked || ''}`
    }
    return isEnglish ? 'DeepSeek API Key not configured' : '未配置 DeepSeek API Key'
  }, [isEnglish, settings])

  const modelStatusText = useMemo(() => {
    if (!settings) return isEnglish ? 'Loading' : '加载中'
    const scale = settings.deepseek_model_scale ?? 'flash'
    const modelName = settings.deepseek_model_name || (scale === 'pro' ? 'deepseek-v4-pro' : 'deepseek-v4-flash')
    return `${scale.toUpperCase()} / ${modelName}`
  }, [isEnglish, settings])

  const syncSettings = (next: AppSettings) => {
    setSettings(next)
    setSavedSettings(next)
  }

  const clearFeedback = () => {
    setError('')
    setSuccess('')
  }

  const handleToggleChange = async (
    key: 'show_agent_debug' | 'save_ai_debug_snapshots',
    value: boolean
  ) => {
    if (!settings || savingToggle) return
    try {
      clearFeedback()
      setSavingToggle(true)
      const nextSettings = await apiClient.updateSettings({ [key]: value })
      syncSettings(nextSettings)
      setSuccess(text.saved)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save settings')
    } finally {
      setSavingToggle(false)
    }
  }

  const handleSaveApiKey = async () => {
    if (!apiKeyInput.trim() || savingKey) return
    try {
      clearFeedback()
      setSavingKey(true)
      const nextSettings = await apiClient.setDeepSeekApiKey(apiKeyInput.trim())
      syncSettings(nextSettings)
      setApiKeyInput('')
      setSuccess(isEnglish ? 'DeepSeek API Key saved' : 'DeepSeek API Key 已保存')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save API key')
    } finally {
      setSavingKey(false)
    }
  }

  const handleClearApiKey = async () => {
    if (savingKey) return
    try {
      clearFeedback()
      setSavingKey(true)
      const nextSettings = await apiClient.clearDeepSeekApiKey()
      syncSettings(nextSettings)
      setSuccess(isEnglish ? 'Manual DeepSeek API Key cleared' : '手动 DeepSeek API Key 已清除')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to clear API key')
    } finally {
      setSavingKey(false)
    }
  }

  const handleModelScaleChange = async (scale: DeepSeekModelScale) => {
    if (!settings || currentModelScale === scale || savingModelScale) return
    try {
      clearFeedback()
      setSavingModelScale(true)
      const nextSettings = await apiClient.updateSettings({ deepseek_model_scale: scale })
      syncSettings(nextSettings)
      setSuccess(
        isEnglish
          ? `DeepSeek model switched to ${nextSettings.deepseek_model_name}`
          : `DeepSeek 模型已切换为 ${nextSettings.deepseek_model_name}`
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to switch model')
    } finally {
      setSavingModelScale(false)
    }
  }

  return (
    <div className="settings-page">
      <div className="settings-hero">
        <div>
          <h1>{text.title}</h1>
          <p>{text.subtitle}</p>
        </div>
      </div>

      {loading ? <p className="settings-loading">{isEnglish ? 'Loading settings...' : '正在加载设置...'}</p> : null}
      {error ? <div className="settings-alert error">{error}</div> : null}
      {success ? <div className="settings-alert success">{success}</div> : null}

      <div className="settings-grid">
        <section className="settings-card">
          <div className="settings-card-header">
            <h2>{text.deepseek}</h2>
            <span className={`settings-status ${settings?.deepseek_api_key_configured ? 'ready' : 'empty'}`}>
              {settings?.deepseek_api_key_configured ? text.available : text.unavailable}
            </span>
          </div>

          <p className="settings-description">{text.status}{aiStatusText}</p>
          <p className="settings-description">{text.model}{modelStatusText}</p>

          <label className="settings-field">
            <span>{text.manualKey}</span>
            <input
              type="password"
              value={apiKeyInput}
              placeholder={text.keyPlaceholder}
              onChange={(e) => setApiKeyInput(e.target.value)}
            />
          </label>

          <div className="settings-actions">
            <button
              type="button"
              className="settings-btn primary"
              onClick={() => void handleSaveApiKey()}
              disabled={!apiKeyInput.trim() || savingKey}
            >
              {savingKey ? text.saving : text.saveKey}
            </button>
            <button
              type="button"
              className="settings-btn secondary"
              onClick={() => void handleClearApiKey()}
              disabled={savingKey || !settings?.using_manual_deepseek_api_key}
            >
              {text.clearKey}
            </button>
          </div>

          <div className="settings-radio-list">
            {MODEL_SCALE_OPTIONS.map((option) => {
              const checked = currentModelScale === option.value
              return (
                <label
                  key={option.value}
                  className={`settings-radio-card ${checked ? 'active' : ''} ${savingModelScale ? 'disabled' : ''}`}
                >
                  <input
                    type="radio"
                    name="deepseek_model_scale"
                    checked={checked}
                    disabled={savingModelScale}
                    onChange={() => void handleModelScaleChange(option.value)}
                  />
                  <div>
                    <strong>{option.title}</strong>
                    <p>{isEnglish ? option.descriptionEn : option.descriptionZh}</p>
                  </div>
                </label>
              )
            })}
          </div>
        </section>

        <section className="settings-card">
          <div className="settings-card-header">
            <h2>{text.ingestion}</h2>
          </div>
          <div className="settings-radio-list">
            <label className="settings-radio-card active">
              <input type="radio" checked readOnly />
              <div>
                <strong>{text.ingestionFixed}</strong>
                <p>{text.ingestionFixedDesc}</p>
              </div>
            </label>
          </div>
        </section>

        <section className="settings-card settings-card-wide">
          <div className="settings-card-header">
            <h2>{text.debug}</h2>
          </div>

          <div className="settings-toggle-list">
            <label className="settings-toggle-item">
              <div>
                <strong>{text.showDebug}</strong>
                <p>{text.showDebugDesc}</p>
              </div>
              <input
                type="checkbox"
                checked={!!settings?.show_agent_debug}
                disabled={savingToggle}
                onChange={(e) => void handleToggleChange('show_agent_debug', e.target.checked)}
              />
            </label>

            <label className="settings-toggle-item">
              <div>
                <strong>{text.saveSnapshot}</strong>
                <p>{text.saveSnapshotDesc}</p>
              </div>
              <input
                type="checkbox"
                checked={!!settings?.save_ai_debug_snapshots}
                disabled={savingToggle}
                onChange={(e) => void handleToggleChange('save_ai_debug_snapshots', e.target.checked)}
              />
            </label>
          </div>
        </section>
      </div>
    </div>
  )
}

export default SettingsPage
