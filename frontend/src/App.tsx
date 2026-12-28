import { Loader2 } from "lucide-react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { Layout } from "./components/Layout";
import AccountsPage from "./pages/Accounts";
import DatasetsPage from "./pages/Datasets";
import ListingDetailPage from "./pages/ListingDetail";
import ListingsPage from "./pages/Listings";
import LoginPage from "./pages/Login";
import ModelLabPage from "./pages/ModelLab";
import OverviewPage from "./pages/Overview";
import ReviewsPage from "./pages/Reviews";
import { AuthProvider, useAuth, WorkspaceProvider } from "./state";

function ProtectedShell() {
  const { user, checking } = useAuth();
  const location = useLocation();
  if (checking) {
    return (
      <div className="app-loading">
        <span className="brand-loader">
          <Loader2 size={22} className="spin" />
        </span>
        <span>Checking your workspace…</span>
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />;
  }
  return <Outlet />;
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <WorkspaceProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route element={<ProtectedShell />}>
              <Route element={<Layout />}>
                <Route index element={<OverviewPage />} />
                <Route path="/listings" element={<ListingsPage />} />
                <Route path="/listings/:id" element={<ListingDetailPage />} />
                <Route path="/reviews" element={<ReviewsPage />} />
                <Route path="/accounts" element={<AccountsPage />} />
                <Route path="/datasets" element={<DatasetsPage />} />
                <Route path="/model" element={<ModelLabPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </WorkspaceProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}
