import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, clearSession, getStoredToken, readStoredUser, storeSession } from "./api";
import type { DatasetOut, User } from "./types";

type ToastTone = "success" | "error" | "info";
interface ToastMessage {
  id: number;
  message: string;
  tone: ToastTone;
}

interface AuthValue {
  user: User | null;
  checking: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() => (getStoredToken() ? readStoredUser() : null));
  const [checking, setChecking] = useState<boolean>(() => Boolean(getStoredToken()));

  const logout = useCallback(() => {
    clearSession();
    setUser(null);
    setChecking(false);
  }, []);

  useEffect(() => {
    const handler = () => logout();
    window.addEventListener("trustlens:unauthorized", handler);
    return () => window.removeEventListener("trustlens:unauthorized", handler);
  }, [logout]);

  useEffect(() => {
    if (!getStoredToken()) return;
    let cancelled = false;
    api
      .me()
      .then((fresh) => {
        if (!cancelled) {
          setUser(fresh);
          const token = getStoredToken();
          if (token) storeSession(token, fresh);
        }
      })
      .catch(() => {
        if (!cancelled) logout();
      })
      .finally(() => {
        if (!cancelled) setChecking(false);
      });
    return () => {
      cancelled = true;
    };
  }, [logout]);

  const login = useCallback(async (email: string, password: string) => {
    const result = await api.login(email, password);
    storeSession(result.access_token, result.user);
    setUser(result.user);
    setChecking(false);
  }, []);

  const value = useMemo(() => ({ user, checking, login, logout }), [user, checking, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}

interface WorkspaceValue {
  datasets: DatasetOut[];
  datasetsLoading: boolean;
  activeDatasetId: number | null;
  activeDataset: DatasetOut | null;
  selectDataset: (id: number) => void;
  refreshDatasets: (preferredId?: number) => Promise<DatasetOut[]>;
  uploadOpen: boolean;
  openUpload: () => void;
  closeUpload: () => void;
  onUploaded: (dataset: DatasetOut) => Promise<void>;
  toasts: ToastMessage[];
  toast: (message: string, tone?: ToastTone) => void;
  dismissToast: (id: number) => void;
}

const WorkspaceContext = createContext<WorkspaceValue | null>(null);
const ACTIVE_DATASET_KEY = "trustlens_active_dataset";

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [datasets, setDatasets] = useState<DatasetOut[]>([]);
  const [datasetsLoading, setDatasetsLoading] = useState(false);
  const [activeDatasetId, setActiveDatasetId] = useState<number | null>(() => {
    const raw = localStorage.getItem(ACTIVE_DATASET_KEY);
    return raw ? Number(raw) || null : null;
  });
  const [uploadOpen, setUploadOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const activeRef = useRef<number | null>(activeDatasetId);
  activeRef.current = activeDatasetId;
  const toastCounter = useRef(0);

  const dismissToast = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, tone: ToastTone = "success") => {
      toastCounter.current += 1;
      const id = Date.now() + toastCounter.current;
      setToasts((current) => [...current.slice(-2), { id, message, tone }]);
      window.setTimeout(() => dismissToast(id), tone === "error" ? 6500 : 4200);
    },
    [dismissToast],
  );

  const refreshDatasets = useCallback(async (preferredId?: number): Promise<DatasetOut[]> => {
    setDatasetsLoading(true);
    try {
      const list = await api.listDatasets();
      setDatasets(list);
      const candidate = preferredId ?? activeRef.current;
      const next = list.find((item) => item.id === candidate)?.id ?? list.find((item) => item.status === "completed")?.id ?? list[0]?.id ?? null;
      setActiveDatasetId(next);
      if (next !== null) localStorage.setItem(ACTIVE_DATASET_KEY, String(next));
      return list;
    } catch (error) {
      toast(error instanceof Error ? error.message : "Could not load datasets.", "error");
      return [];
    } finally {
      setDatasetsLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    if (!user) {
      setDatasets([]);
      setActiveDatasetId(null);
      return;
    }
    void refreshDatasets();
  }, [user, refreshDatasets]);

  const selectDataset = useCallback((id: number) => {
    setActiveDatasetId(id);
    localStorage.setItem(ACTIVE_DATASET_KEY, String(id));
  }, []);

  const onUploaded = useCallback(
    async (dataset: DatasetOut) => {
      await refreshDatasets(dataset.id);
      setUploadOpen(false);
      navigate("/");
      toast(`“${dataset.name}” was analysed: ${dataset.listing_count} listings and ${dataset.review_count} reviews.`);
    },
    [navigate, refreshDatasets, toast],
  );

  const activeDataset = datasets.find((dataset) => dataset.id === activeDatasetId) ?? null;
  const value = useMemo<WorkspaceValue>(
    () => ({
      datasets,
      datasetsLoading,
      activeDatasetId,
      activeDataset,
      selectDataset,
      refreshDatasets,
      uploadOpen,
      openUpload: () => setUploadOpen(true),
      closeUpload: () => setUploadOpen(false),
      onUploaded,
      toasts,
      toast,
      dismissToast,
    }),
    [datasets, datasetsLoading, activeDatasetId, activeDataset, selectDataset, refreshDatasets, uploadOpen, onUploaded, toasts, toast, dismissToast],
  );
  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceValue {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("useWorkspace must be used inside WorkspaceProvider");
  return value;
}

