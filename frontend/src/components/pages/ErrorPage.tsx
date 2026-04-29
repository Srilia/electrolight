import { useNavigate } from 'react-router-dom'
import './ErrorPage.css'

function ErrorPage() {
  const navigate = useNavigate()

  return (
    <div className="error-page">
      <div className="error-content">
        <div className="error-icon">404</div>
        <h1>页面未找到</h1>
        <p>抱歉，您访问的页面不存在或已被移除。</p>

        <div className="error-actions">
          <button className="error-btn primary" onClick={() => navigate('/')}>
            返回首页
          </button>
          <button className="error-btn secondary" onClick={() => navigate('/search')}>
            搜索文献
          </button>
        </div>

        <div className="error-suggestions">
          <h3>您可能需要：</h3>
          <ul>
            <li onClick={() => navigate('/')}>首页</li>
            <li onClick={() => navigate('/upload')}>上传文献</li>
            <li onClick={() => navigate('/search')}>搜索文献</li>
            <li onClick={() => navigate('/chat')}>智能问答</li>
          </ul>
        </div>
      </div>
    </div>
  )
}

export default ErrorPage
