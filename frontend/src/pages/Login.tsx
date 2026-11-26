import { Activity } from "lucide-react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { LoginForm } from "../components/forms/LoginForm";
import { useAuth } from "../hooks/useAuth";

export default function Login() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const from = (useLocation().state as { from?: string } | null)?.from || "/";
  if (user) return <Navigate to={from} replace />;

  return (
    <main className="flex min-h-screen items-center justify-center px-4">
      <div className="card w-full max-w-sm">
        <div className="mb-6 flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-white"><Activity className="h-5 w-5" aria-hidden /></span>
          <div>
            <h1 className="text-lg font-semibold text-ink">CivicHealth staff sign in</h1>
            <p className="text-xs text-ink-secondary">For administrators and analysts</p>
          </div>
        </div>
        <LoginForm onSubmit={async (v) => { await login(v.email, v.password); navigate(from, { replace: true }); }} />
        <p className="mt-6 text-center text-xs text-ink-secondary">
          Public dashboards don't need an account. <Link to="/" className="text-brand underline">Browse the data</Link>
        </p>
      </div>
    </main>
  );
}
