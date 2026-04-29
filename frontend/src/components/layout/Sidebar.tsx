import { Link } from 'react-router-dom'
import { useI18n } from '@/i18n'
import './Sidebar.css'

function Sidebar() {
  const { t } = useI18n()

  return (
    <aside className="sidebar">
      <div className="sidebar-content">
        <h3 className="sidebar-title">{t('sidebar.quickActions')}</h3>

        <div className="sidebar-group">
          <h4 className="group-title">{t('sidebar.libraryGroup')}</h4>
          <ul className="sidebar-menu">
            <li><Link to="/upload">{t('sidebar.uploadNew')}</Link></li>
            <li><Link to="/formulations">{t('sidebar.viewAll')}</Link></li>
            <li><Link to="/search">{t('sidebar.search')}</Link></li>
          </ul>
        </div>

        <div className="sidebar-group">
          <h4 className="group-title">{t('sidebar.chatGroup')}</h4>
          <ul className="sidebar-menu">
            <li><Link to="/chat">{t('sidebar.enterChat')}</Link></li>
          </ul>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar
