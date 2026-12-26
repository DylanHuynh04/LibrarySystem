import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { HelpPage } from './pages/HelpPage';
import { HandbookPage } from './pages/HandbookPage';
import { CatalogPage } from './pages/CatalogPage';
import { EbooksPage } from './pages/EbooksPage';
import { MyLoansPage } from './pages/MyLoansPage';
import { ScannerPage } from './pages/ScannerPage';
import { DeskPage } from './pages/DeskPage';
import { InventoryPage } from './pages/InventoryPage';
import { ILLPage } from './pages/ILLPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { NotificationsPage } from './pages/NotificationsPage';
import { AdminPage } from './pages/AdminPage';

const defaultHomeForRole = (role?: string) => {
  if (role === 'LIBRARIAN') return '/desk';
  if (role && ['ADMIN', 'ACCOUNTANT', 'INVENTORY'].includes(role)) return '/analytics';
  return '/catalog';
};

const Protected: React.FC<{ children: React.ReactNode; roles?: string[] }> = ({ children, roles }) => {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: 40 }}>Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) {
    return <Navigate to={defaultHomeForRole(user.role)} replace />;
  }
  return <Layout>{children}</Layout>;
};

const PublicOrLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user } = useAuth();
  return user ? <Layout>{children}</Layout> : <>{children}</>;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/help" element={<PublicOrLayout><HelpPage /></PublicOrLayout>} />
          <Route path="/handbook" element={<PublicOrLayout><HandbookPage /></PublicOrLayout>} />
          <Route path="/catalog" element={<Protected><CatalogPage /></Protected>} />
          <Route path="/ebooks" element={<Protected><EbooksPage /></Protected>} />
          <Route path="/my-loans" element={<Protected roles={['STUDENT', 'LECTURER', 'ADMIN']}><MyLoansPage /></Protected>} />
          <Route path="/scanner" element={<Protected><ScannerPage /></Protected>} />
          <Route path="/desk" element={<Protected roles={['LIBRARIAN', 'ADMIN']}><DeskPage /></Protected>} />
          <Route path="/inventory" element={<Protected roles={['LIBRARIAN', 'INVENTORY', 'ACCOUNTANT', 'ADMIN']}><InventoryPage /></Protected>} />
          <Route path="/ill" element={<Protected><ILLPage /></Protected>} />
          <Route path="/analytics" element={<Protected roles={['LIBRARIAN', 'INVENTORY', 'ACCOUNTANT', 'ADMIN']}><AnalyticsPage /></Protected>} />
          <Route path="/notifications" element={<Protected><NotificationsPage /></Protected>} />
          <Route path="/admin" element={<Protected roles={['ADMIN']}><AdminPage /></Protected>} />
          <Route path="/" element={<Navigate to="/catalog" replace />} />
          <Route path="*" element={<Navigate to="/catalog" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
