import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import {
  clearStoredToken,
  getCurrentUser,
  getStoredToken,
  login as loginRequest,
  register as registerRequest,
  storeToken,
  updateCurrentUser,
} from "./api/client";
import type {
  LoginPayload,
  RegisterPayload,
  UpdateProfilePayload,
  User,
} from "./types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  updateProfile: (payload: UpdateProfilePayload) => Promise<void>;
  logout: () => void;
  sessionExpired: boolean;
  acknowledgeExpiredSession: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    function handleExpired(): void {
      clearStoredToken();
      setUser(null);
      setSessionExpired(true);
    }

    window.addEventListener("classwork-session-expired", handleExpired);
    return () =>
      window.removeEventListener("classwork-session-expired", handleExpired);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setLoading(false);
      return;
    }

    let active = true;
    getCurrentUser()
      .then((currentUser) => {
        if (active) {
          setUser(currentUser);
        }
      })
      .catch(() => {
        clearStoredToken();
        if (active) {
          setSessionExpired(true);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, []);

  async function login(payload: LoginPayload): Promise<void> {
    const result = await loginRequest(payload);
    storeToken(result.access_token);
    setSessionExpired(false);
    setUser(result.user);
  }

  async function register(payload: RegisterPayload): Promise<void> {
    const result = await registerRequest(payload);
    storeToken(result.access_token);
    setSessionExpired(false);
    setUser(result.user);
  }

  async function updateProfile(payload: UpdateProfilePayload): Promise<void> {
    const updatedUser = await updateCurrentUser(payload);
    setUser(updatedUser);
  }

  function logout(): void {
    clearStoredToken();
    setUser(null);
    setSessionExpired(false);
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        login,
        register,
        updateProfile,
        logout,
        sessionExpired,
        acknowledgeExpiredSession: () => setSessionExpired(false),
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth 必须在 AuthProvider 内使用");
  }
  return context;
}
