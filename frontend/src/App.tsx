/**
 * App 主组件 - 路由配置
 */

import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import Layout from '@/components/layout/Layout'
import HomePage from '@/components/pages/HomePage'
import UploadPage from '@/components/pages/UploadPage'
import SearchPage from '@/components/pages/SearchPage'
import ChatPage from '@/components/pages/ChatPage'
import DocumentDetailPage from '@/components/pages/DocumentDetailPage'
import FormulaLibraryPage from '@/components/pages/FormulaLibraryPage'
import ErrorPage from '@/components/pages/ErrorPage'
import SettingsPage from '@/components/pages/SettingsPage'
import HelpPage from '@/components/pages/HelpPage'

function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/upload" element={<UploadPage />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/formulations" element={<FormulaLibraryPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/help" element={<HelpPage />} />
          <Route path="/document/:id" element={<DocumentDetailPage />} />
          <Route path="/404" element={<ErrorPage />} />
          <Route path="*" element={<Navigate to="/404" replace />} />
        </Routes>
      </Layout>
    </Router>
  )
}

export default App
