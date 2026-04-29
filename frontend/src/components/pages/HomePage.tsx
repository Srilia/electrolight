import { useNavigate } from 'react-router-dom'
import { useI18n } from '@/i18n'
import './HomePage.css'

function HomePage() {
  const navigate = useNavigate()
  const { language, setLanguage, dict } = useI18n()
  const home = dict.home

  return (
    <div className="home-page">
      <section className="hero-panel">
        <div className="hero-copy">
          <div className="hero-topbar">
            <p className="hero-kicker">{home.kicker}</p>
            <div className="home-language-switch">
              <span>{home.switchLabel}</span>
              <button
                type="button"
                className={`home-language-btn ${language === 'zh' ? 'active' : ''}`}
                onClick={() => setLanguage('zh')}
              >
                中文
              </button>
              <button
                type="button"
                className={`home-language-btn ${language === 'en' ? 'active' : ''}`}
                onClick={() => setLanguage('en')}
              >
                EN
              </button>
            </div>
          </div>
          <h1>{home.title}</h1>
          <p className="hero-subtitle">{home.subtitle}</p>

          <div className="hero-actions">
            <button className="hero-btn hero-btn-primary" onClick={() => navigate('/upload')}>
              {home.upload}
            </button>
            <button className="hero-btn hero-btn-secondary" onClick={() => navigate('/formulations')}>
              {home.library}
            </button>
          </div>

          <div className="hero-metrics">
            <div className="metric-card">
              <span className="metric-label">{home.metrics.organization}</span>
              <strong>{home.metrics.organizationValue}</strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">{home.metrics.retrieval}</span>
              <strong>{home.metrics.retrievalValue}</strong>
            </div>
            <div className="metric-card">
              <span className="metric-label">{home.metrics.scenario}</span>
              <strong>{home.metrics.scenarioValue}</strong>
            </div>
          </div>
        </div>

        <div className="hero-aside">
          <div className="hero-card">
            <h2>{home.usageTitle}</h2>
            <ul className="hero-scenarios">
              {home.usageItems.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <section className="home-section">
        <div className="section-heading">
          <p className="section-kicker">{home.capabilitiesKicker}</p>
          <h2>{home.capabilitiesTitle}</h2>
        </div>

        <div className="capability-grid">
          {home.capabilities.map((item, index) => (
            <article className="capability-card" key={item.title}>
              <h3>{item.title}</h3>
              <p>{item.text}</p>
              <button
                className="inline-link"
                onClick={() =>
                  navigate(index === 0 ? '/upload' : index === 1 ? '/formulations' : '/chat')
                }
              >
                {item.cta}
              </button>
            </article>
          ))}
        </div>
      </section>

      <section className="home-section muted">
        <div className="section-heading">
          <p className="section-kicker">{home.workflowKicker}</p>
          <h2>{home.workflowTitle}</h2>
        </div>

        <div className="workflow-grid">
          {home.workflow.map(([title, text], index) => (
            <div className="workflow-step" key={title}>
              <span className="workflow-index">{String(index + 1).padStart(2, '0')}</span>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}

export default HomePage
