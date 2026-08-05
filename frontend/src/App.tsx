import { useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { clearStoredToken, getStoredToken } from "./api/client";
import { Layout } from "./components/Layout";
import { AgentPage } from "./pages/AgentPage";
import { ComponentDetailPage } from "./pages/ComponentDetailPage";
import { ComponentsPage } from "./pages/ComponentsPage";
import { InventoryPage } from "./pages/InventoryPage";
import { Login } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { PillarDetailPage } from "./pages/PillarDetailPage";
import { ProductionOrderDetailPage } from "./pages/ProductionOrderDetailPage";
import { ProductionPage } from "./pages/ProductionPage";
import { PurchaseOrderDetailPage } from "./pages/PurchaseOrderDetailPage";
import { PurchaseOrdersPage } from "./pages/PurchaseOrdersPage";
import { RiskCaseDetailPage } from "./pages/RiskCaseDetailPage";
import { RiskCasesPage } from "./pages/RiskCasesPage";
import { ShipmentDetailPage } from "./pages/ShipmentDetailPage";
import { ShipmentsPage } from "./pages/ShipmentsPage";
import { SupplierDetailPage } from "./pages/SupplierDetailPage";
import { SuppliersPage } from "./pages/SuppliersPage";
import { UsersPage } from "./pages/UsersPage";
import { LiveDataProvider } from "./state/LiveDataContext";
import { ThemeProvider } from "./state/ThemeContext";

export function App() {
  const [loggedIn, setLoggedIn] = useState(() => Boolean(getStoredToken()));

  function logout() {
    clearStoredToken();
    setLoggedIn(false);
  }

  return (
    <ThemeProvider>
      {loggedIn ? (
        <LiveDataProvider onSessionExpired={logout}>
          <BrowserRouter>
            <Routes>
              <Route element={<Layout onLogout={logout} />}>
                <Route index element={<Overview />} />
                <Route path="cases" element={<RiskCasesPage />} />
                <Route path="cases/:id" element={<RiskCaseDetailPage />} />
                <Route path="suppliers" element={<SuppliersPage />} />
                <Route path="suppliers/:id" element={<SupplierDetailPage />} />
                <Route path="components" element={<ComponentsPage />} />
                <Route path="components/:id" element={<ComponentDetailPage />} />
                <Route path="purchase-orders" element={<PurchaseOrdersPage />} />
                <Route path="purchase-orders/:id" element={<PurchaseOrderDetailPage />} />
                <Route path="shipments" element={<ShipmentsPage />} />
                <Route path="shipments/:id" element={<ShipmentDetailPage />} />
                <Route path="inventory" element={<InventoryPage />} />
                <Route path="production" element={<ProductionPage />} />
                <Route path="production-orders/:id" element={<ProductionOrderDetailPage />} />
                <Route path="pillars/:name" element={<PillarDetailPage />} />
                <Route path="agent" element={<AgentPage />} />
                <Route path="admin/users" element={<UsersPage />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </LiveDataProvider>
      ) : (
        <Login onLoggedIn={() => setLoggedIn(true)} />
      )}
    </ThemeProvider>
  );
}
