/**
 * CRM LIRAH - Application principale
 * Architecture modulaire pour faciliter l'extension
 */
import './index.css';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Toaster } from 'sonner';

// Layouts
import DashboardLayout from './layouts/DashboardLayout';

// Pages
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import DocumentsPage from './pages/DocumentsPage';
import AutorisationsPage from './pages/AutorisationsPage';
import UtilisateursPage from './pages/UtilisateursPage';
import StatistiquesPage from './pages/StatistiquesPage';
import PublicDocumentPage from './pages/PublicDocumentPage';

// Route protégée
function ProtectedRoute({ children, requiredRoles = [] }) {
  const { isAuthenticated, loading, hasRole } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  // Vérifier les rôles si spécifiés
  if (requiredRoles.length > 0 && !requiredRoles.some((role) => hasRole(role))) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

// Redirection si déjà connecté
function AuthRedirect({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="w-8 h-8 border-2 border-blue-600 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Routes publiques */}
          <Route path="/d/:token" element={<PublicDocumentPage />} />

          {/* Login */}
          <Route
            path="/login"
            element={
              <AuthRedirect>
                <LoginPage />
              </AuthRedirect>
            }
          />

          {/* Routes protégées */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="documents" element={<DocumentsPage />} />
            <Route path="autorisations" element={<AutorisationsPage />} />
            <Route
              path="utilisateurs"
              element={
                <ProtectedRoute requiredRoles={['admin', 'directeur']}>
                  <UtilisateursPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="statistiques"
              element={
                <ProtectedRoute requiredRoles={['admin', 'directeur']}>
                  <StatistiquesPage />
                </ProtectedRoute>
              }
            />
          </Route>

          {/* Catch all */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-right" richColors />
    </AuthProvider>
  );
}

export default App;
