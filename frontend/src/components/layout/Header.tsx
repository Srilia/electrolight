import { useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useI18n } from '@/i18n'
import './Header.css'

function Header() {
  const { language, setLanguage, t } = useI18n()

  useEffect(() => {
    document.title = language === 'en' ? 'electrolight' : '电解智'
  }, [language])

  return (
    <header className="header">
      <div className="header-content">
        <Link to="/" className="header-logo">
          <span className="logo-text">{t('brand')}</span>
        </Link>

        <nav className="header-nav">
          <Link to="/" className="nav-link">{t('header.home')}</Link>
          <Link to="/search" className="nav-link">{t('header.search')}</Link>
          <Link to="/formulations" className="nav-link">{t('header.library')}</Link>
          <Link to="/chat" className="nav-link">{t('header.chat')}</Link>
          <Link to="/upload" className="nav-link">{t('header.upload')}</Link>
        </nav>

        <div className="header-right">
          <div className="language-switch">
            <button
              type="button"
              className={`language-btn ${language === 'zh' ? 'active' : ''}`}
              onClick={() => setLanguage('zh')}
            >
              中文
            </button>
            <button
              type="button"
              className={`language-btn ${language === 'en' ? 'active' : ''}`}
              onClick={() => setLanguage('en')}
            >
              EN
            </button>
          </div>
          <Link to="/settings" className="header-btn">{t('header.settings')}</Link>
          <Link to="/help" className="header-btn">{t('header.help')}</Link>
        </div>
      </div>
    </header>
  )
}

export default Header
