"use client";
// The one sign-in shared by every page, the API call that uses it, and the sign-in form.

// React tools: shared values, state, and running code when the app opens
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

// Where the backend API runs
export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// Sends a request to the API; throws the API's explanation when it refuses
export type Call = (path: string, method?: string, body?: unknown) => Promise<any>;

type Auth = {
  ready: boolean; // false until the saved sign-in has been read
  token: string | null;
  role: string | null;
  call: Call;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => void;
};

const AuthContext = createContext<Auth | null>(null);

// The text of an error answer from the API, whatever shape it has
function explain(body: any): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (detail?.message) return detail.message + (detail.reasons?.length ? ` (${detail.reasons.join(", ")})` : "");
  return "Something went wrong";
}

// One request with a JSON body and answer
async function send(path: string, method: string, body: unknown, token: string | null) {
  const response = await fetch(`${API}${path}`, {
    method,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body === undefined ? undefined : JSON.stringify(body),
  }).catch(() => {
    throw new Error("The API is not running");
  });
  return { response, data: await response.json().catch(() => ({})) };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [role, setRole] = useState<string | null>(null);

  // Keep the sign-in for this browser tab
  useEffect(() => {
    setToken(sessionStorage.getItem("token"));
    setRole(sessionStorage.getItem("role"));
    setReady(true);
  }, []);

  // Forget the sign-in
  const signOut = useCallback(() => {
    sessionStorage.clear();
    setToken(null);
    setRole(null);
  }, []);

  const call = useCallback<Call>(
    async (path, method = "GET", body) => {
      const { response, data } = await send(path, method, body, token);
      // An expired sign-in goes back to the form
      if (response.status === 401) signOut();
      if (!response.ok) throw new Error(explain(data));
      return data;
    },
    [token, signOut]
  );

  const signIn = useCallback(async (username: string, password: string) => {
    const { response, data } = await send("/auth/login", "POST", { username, password }, null);
    if (!response.ok) throw new Error(explain(data));
    sessionStorage.setItem("token", data.access_token);
    sessionStorage.setItem("role", data.role);
    setToken(data.access_token);
    setRole(data.role);
  }, []);

  return <AuthContext.Provider value={{ ready, token, role, call, signIn, signOut }}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  return useContext(AuthContext)!;
}

// The sign-in form, shown instead of a page that needs a signed-in user
function SignIn({ title }: { title: string }) {
  const { signIn } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    await signIn(username, password).catch((problem: Error) => setError(problem.message));
  };

  return (
    <div className="card signin">
      <h1>{title}</h1>
      <p className="muted">Sign in with one of the four demo users.</p>
      <div className="actions">
        {["viewer", "analyst", "manager", "approver"].map((name) => (
          <button key={name} type="button" className={`small ${username === name ? "primary" : ""}`} onClick={() => setUsername(name)}>{name}</button>
        ))}
      </div>
      <form onSubmit={submit}>
        <label>Username<input name="username" value={username} onChange={(e) => setUsername(e.target.value)} autoComplete="username" required /></label>
        <label>Password<input name="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required /></label>
        <button type="submit" className="primary">Sign in</button>
      </form>
      {error && <p className="note bad">{error}</p>}
    </div>
  );
}

// Shows its content only to a signed-in user
export function Protected({ title, children }: { title: string; children: ReactNode }) {
  const { ready, token } = useAuth();
  if (!ready) return null;
  return token ? <>{children}</> : <SignIn title={title} />;
}
