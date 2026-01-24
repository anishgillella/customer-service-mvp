/**
 * Authentication utilities and state management.
 */

import { create } from "zustand";
import { persist } from "zustand/middleware";
import { authApi } from "./api";

interface User {
  id: string;
  tenantId: string;
  email: string;
  name: string;
  role: string;
  tenantName: string;
  tenantSlug: string;
}

interface AuthState {
  user: User | null;
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;

  // Actions
  login: (email: string, password: string, rememberMe?: boolean) => Promise<void>;
  logout: () => Promise<void>;
  refreshTokens: () => Promise<void>;
  loadUser: () => Promise<void>;
  clearError: () => void;
}

export const useAuth = create<AuthState>()(
  persist(
    (set, get) => ({
      user: null,
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,
      error: null,

      login: async (email: string, password: string, rememberMe = false) => {
        set({ isLoading: true, error: null });

        try {
          const tokens = await authApi.login(email, password, rememberMe);

          set({
            accessToken: tokens.access_token,
            refreshToken: tokens.refresh_token,
            isAuthenticated: true,
          });

          // Load user profile
          await get().loadUser();
        } catch (err) {
          const message =
            err instanceof Error ? err.message : "Login failed";
          set({ error: message, isAuthenticated: false });
          throw err;
        } finally {
          set({ isLoading: false });
        }
      },

      logout: async () => {
        const { accessToken } = get();

        try {
          if (accessToken) {
            await authApi.logout(accessToken);
          }
        } catch {
          // Ignore logout errors
        } finally {
          set({
            user: null,
            accessToken: null,
            refreshToken: null,
            isAuthenticated: false,
            error: null,
          });
        }
      },

      refreshTokens: async () => {
        const { refreshToken } = get();

        if (!refreshToken) {
          set({ isAuthenticated: false });
          return;
        }

        try {
          const tokens = await authApi.refresh(refreshToken);

          set({
            accessToken: tokens.access_token,
            refreshToken: tokens.refresh_token,
            isAuthenticated: true,
          });
        } catch {
          // Refresh failed, logout
          await get().logout();
        }
      },

      loadUser: async () => {
        const { accessToken } = get();

        if (!accessToken) {
          return;
        }

        try {
          const userData = await authApi.me(accessToken);

          set({
            user: {
              id: userData.id,
              tenantId: userData.tenant_id,
              email: userData.email,
              name: userData.name,
              role: userData.role,
              tenantName: userData.tenant_name,
              tenantSlug: userData.tenant_slug,
            },
            isAuthenticated: true,
          });
        } catch {
          // Token might be expired, try refresh
          await get().refreshTokens();
        }
      },

      clearError: () => set({ error: null }),
    }),
    {
      name: "humoniq-auth",
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
      }),
    }
  )
);

// Helper to get current token for API calls
export function getAccessToken(): string | null {
  return useAuth.getState().accessToken;
}

// Helper to check if user has specific role
export function hasRole(role: string | string[]): boolean {
  const user = useAuth.getState().user;
  if (!user) return false;

  if (Array.isArray(role)) {
    return role.includes(user.role);
  }

  return user.role === role;
}
