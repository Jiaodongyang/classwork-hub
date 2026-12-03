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
} from "./api/client";
import type {
  LoginPayload,
  RegisterPayload,
  User,
} from "./types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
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
