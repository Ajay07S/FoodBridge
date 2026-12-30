import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { useAuth } from './context/AuthContext';
import { AdminPage } from './pages/AdminPage';
import { CreateDonationPage } from './pages/CreateDonationPage';
import { DashboardPage } from './pages/DashboardPage';
import { DonationDetailPage } from './pages/DonationDetailPage';
import { DonationsPage } from './pages/DonationsPage';
import { LoginPage } from './pages/LoginPage';
import { OrganizationsPage } from './pages/OrganizationsPage';
import { PickupsPage } from './pages/PickupsPage';
import { RegisterPage } from './pages/RegisterPage';
import { RequestsPage } from './pages/RequestsPage';

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading FoodLoop...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <Layout>{children}</Layout>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/dashboard" element={<Protected><DashboardPage /></Protected>} />
      <Route path="/donations" element={<Protected><DonationsPage /></Protected>} />
      <Route path="/donations/new" element={<Protected><CreateDonationPage /></Protected>} />
      <Route path="/donations/:id" element={<Protected><DonationDetailPage /></Protected>} />
      <Route path="/requests" element={<Protected><RequestsPage /></Protected>} />
      <Route path="/pickups" element={<Protected><PickupsPage /></Protected>} />
      <Route path="/organizations" element={<Protected><OrganizationsPage /></Protected>} />
      <Route path="/admin" element={<Protected><AdminPage /></Protected>} />
      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}

export default App;
