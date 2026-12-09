import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { LoginPage } from './pages/auth/LoginPage'
import { RegisterPage } from './pages/auth/RegisterPage'
import { AppLayout } from './layouts/AppLayout'
import { DashboardPage } from './pages/dashboard/DashboardPage'
import { WorkflowsPage } from './pages/workflows/WorkflowsPage'
import { FileUploadPage } from './pages/files/FileUploadPage'
import { FilesPage } from './pages/files/FilesPage'
import { ExecutionHistoryPage } from './pages/executions/ExecutionHistoryPage'
import { IntegrationsPage } from './pages/integrations/IntegrationsPage'
import { WorkspaceSettingsPage } from './pages/settings/WorkspaceSettingsPage'

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />

        {/* Authenticated Enterprise Application Shell */}
        <Route element={<AppLayout />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/workflows" element={<WorkflowsPage />} />
          <Route path="/upload" element={<FileUploadPage />} />
          <Route path="/files" element={<FilesPage />} />
          <Route path="/executions" element={<ExecutionHistoryPage />} />
          <Route path="/integrations" element={<IntegrationsPage />} />
          <Route path="/settings" element={<WorkspaceSettingsPage />} />
        </Route>

        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
