import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { fetchFeatures } from "./lib/api";
import { RoleSwitcher } from "./components/RoleSwitcher";
import { DemoClockControl } from "./components/DemoClockControl";
import { useAuth } from "./lib/auth";
import OfficerDashboard from "./apps/officer/Dashboard";
import LodgeWork from "./apps/officer/LodgeWork";
import WorkDetail from "./apps/officer/WorkDetail";
import ReviewList from "./apps/officer/ReviewList";
import CitizenReports from "./apps/officer/CitizenReports";
import MyTasks from "./apps/field/MyTasks";
import PublicBrowse from "./apps/public/Browse";
import PublicWorkPage from "./apps/public/WorkPage";

export default function App() {
  const { user } = useAuth();
  const { data: features } = useQuery({
    queryKey: ["features"],
    queryFn: fetchFeatures,
  });

  const optionalModules = features?.modules ?? [];
  const canTriageReports = user && ["authority", "coordinator"].includes(user.role);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-slate-900 text-white border-b border-slate-700">
        <div className="max-w-7xl mx-auto px-4 py-2 min-h-14 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <Link to="/officer" className="font-semibold tracking-tight whitespace-nowrap">
              Khagaria Work Platform
            </Link>
            <nav className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-200">
              <Link to="/officer" className="hover:text-white whitespace-nowrap">Dashboard</Link>
              <Link to="/officer/works/new" className="hover:text-white whitespace-nowrap">Lodge Work</Link>
              <Link to="/officer/review" className="hover:text-white whitespace-nowrap">Review Hub</Link>
              {canTriageReports && (
                <Link to="/officer/citizen-reports" className="hover:text-white whitespace-nowrap">
                  Citizen Reports
                </Link>
              )}
              <Link to="/field" className="hover:text-white whitespace-nowrap">Field Tasks</Link>
              <Link to="/public" className="hover:text-white whitespace-nowrap">Public Portal</Link>
              {optionalModules.includes("assets") && (
                <span className="text-slate-400 whitespace-nowrap">Assets</span>
              )}
              {optionalModules.includes("integrations") && (
                <span className="text-slate-400 whitespace-nowrap">Integrations</span>
              )}
            </nav>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href="/public"
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-slate-100 border border-slate-500 rounded px-2.5 py-1 hover:bg-slate-800 whitespace-nowrap"
            >
              Open Public Portal ↗
            </a>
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
          <Route path="/officer/citizen-reports" element={<CitizenReports />} />
          <Route path="/field" element={<MyTasks />} />
          <Route path="/public" element={<PublicBrowse />} />
          <Route path="/public/works/:code" element={<PublicWorkPage />} />
          <Route
            path="*"
            element={
              <section className="bg-white border border-slate-200 rounded-md p-6 text-center space-y-2">
                <h1 className="text-lg font-semibold text-slate-900">Page not found</h1>
                <p className="text-sm text-slate-600">
                  Use the navigation bar above or return to the{" "}
                  <Link to="/officer" className="text-blue-700 underline">
                    Officer Dashboard
                  </Link>{" "}
                  or{" "}
                  <Link to="/public" className="text-blue-700 underline">
                    Public Portal
                  </Link>
                  .
                </p>
              </section>
            }
          />
        </Routes>
      </main>
    </div>
  );
}
