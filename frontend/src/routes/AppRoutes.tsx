import { Link, Route, Routes } from "react-router-dom";
import { AppLayout } from "../components/layout/AppLayout";
import Alerts from "../pages/Alerts";
import Dashboard from "../pages/Dashboard";
import DataSources from "../pages/DataSources";
import Expenditure from "../pages/Expenditure";
import FundAllocation from "../pages/FundAllocation";
import HealthFacilities from "../pages/HealthFacilities";
import HealthImpact from "../pages/HealthImpact";
import Login from "../pages/Login";
import Reports from "../pages/Reports";
import Settings from "../pages/Settings";
import { RequireRole } from "./RequireRole";

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="funds" element={<FundAllocation />} />
        <Route path="expenditure" element={<Expenditure />} />
        <Route path="facilities" element={<HealthFacilities />} />
        <Route path="health-impact" element={<HealthImpact />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="reports" element={<Reports />} />
        <Route path="data-sources" element={<DataSources />} />
        <Route path="settings" element={<RequireRole><Settings /></RequireRole>} />
        <Route path="*" element={<div className="card"><p className="text-sm">Page not found. <Link className="text-brand underline" to="/">Back to dashboard</Link></p></div>} />
      </Route>
    </Routes>
  );
}
