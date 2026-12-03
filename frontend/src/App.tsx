import { useAuth } from "./auth";
import { AuthPage } from "./pages/AuthPage";
import { StudentHomePage } from "./pages/StudentHomePage";
import { TeacherHomePage } from "./pages/TeacherHomePage";

export default function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <main className="loading-screen" aria-live="polite">
        <div className="loading-mark">班</div>
        <p>正在恢复登录状态…</p>
      </main>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  return user.role === "teacher" ? <TeacherHomePage /> : <StudentHomePage />;
}
