import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchFeatures } from "./lib/api";
import { RoleSwitcher } from "./components/RoleSwitcher";
import { DemoClockControl } from "./components/DemoClockControl";
import OfficerDashboard from "./apps/officer/Dashboard";
import LodgeWork from "./apps/officer/LodgeWork";
import WorkDetail from "./apps/officer/WorkDetail";
import ReviewList from "./apps/officer/ReviewList";
import MyTasks from "./apps/field/MyTasks";
import PublicBrowse from "./apps/public/Browse";
import PublicWorkPage from "./apps/public/WorkPage";

export default function App() {
  const { data: features } = useQuery({
    queryKey: ["features"],
    queryFn: fetchFeatures,
  });

  const optionalModules = features?.modules ?? [];

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-slate-900 text-white border-b border-slate-700">
        <div className="max-w-7xl mx-auto px-4 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <Link to="/officer" className="font-semibold tracking-tight whitespace-nowrap">
              Khagaria Work Platform
            </Link>
            <nav className="flex items-center gap-4 text-sm text-slate-200">
              <Link to="/officer" className="hover:text-white">Dashboard</Link>
              <Link to="/officer/works/new" className="hover:text-white">Lodge Work</Link>
              <Link to="/officer/review" className="hover:text-white">Review Hub</Link>
              <Link to="/field" className="hover:text-white">Field Tasks</Link>
              <Link to="/public" className="hover:text-white">Public Portal</Link>
              {optionalModules.includes("assets") && (
                <span className="text-slate-400">Assets</span>
              )}
              {optionalModules.includes("integrations") && (
                <span className="text-slate-400">Integrations</span>
              )}
            </nav>
          </div>
          <div className="flex items-center gap-2">
            <DemoClockControl />
            <RoleSwitcher />
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        <Routes>
          <Route path="/" element={<Navigate to="/officer" replace />} />
          <Route path="/officer" element={<OfficerDashboard />} />
          <Route path="/officer/works/new" element={<LodgeWork />} />
          <Route path="/officer/works/:id" element={<WorkDetail />} />
          <Route path="/officer/review" element={<ReviewList />} />
          <Route path="/field" element={<MyTasks />} />
          <Route path="/public" element={<PublicBrowse />} />
          <Route path="/public/works/:code" element={<PublicWorkPage />} />
        </Routes>
      </main>
    </div>
  );
}
