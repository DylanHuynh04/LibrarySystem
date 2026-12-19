import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { HelpPage } from './pages/HelpPage';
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

const Protected: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <div style={{ padding: 40 }}>Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
};

const HelpRoute: React.FC = () => {
  const { user } = useAuth();
  return user ? <Layout><HelpPage /></Layout> : <HelpPage />;
};

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/help" element={<HelpRoute />} />
          <Route path="/catalog" element={<Protected><CatalogPage /></Protected>} />
          <Route path="/ebooks" element={<Protected><EbooksPage /></Protected>} />
          <Route path="/my-loans" element={<Protected><MyLoansPage /></Protected>} />
          <Route path="/scanner" element={<Protected><ScannerPage /></Protected>} />
          <Route path="/desk" element={<Protected><DeskPage /></Protected>} />
          <Route path="/inventory" element={<Protected><InventoryPage /></Protected>} />
          <Route path="/ill" element={<Protected><ILLPage /></Protected>} />
          <Route path="/analytics" element={<Protected><AnalyticsPage /></Protected>} />
          <Route path="/notifications" element={<Protected><NotificationsPage /></Protected>} />
          <Route path="/admin" element={<Protected><AdminPage /></Protected>} />
          <Route path="/" element={<Navigate to="/catalog" replace />} />
          <Route path="*" element={<Navigate to="/catalog" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
