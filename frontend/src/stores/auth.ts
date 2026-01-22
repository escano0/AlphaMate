/**
 * Auth Store - Authentication state management
 */

import { create } from "zustand";
import { persist } from "zustand/middleware";

interface User {
  id: number;
  username: string;
  email: string;
  full_name: string | null;
  initial_capital: number;
  cash: number;
}

interface RegisterData {
  username: string;
  email: string;
  password: string;
  full_name?: string;
}

interface AuthState {
  // Data
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;

  // Status
  loading: boolean;
  error: string | null;

  // Actions
  login: (username: string, password: string) => Promise<void>;
  register: (data: RegisterData) => Promise<void>;
  logout: () => void;
  checkAuth: () => Promise<void>;
  clearError: () => void;
}

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export const useAuthStore = create<AuthState>()(
  persist(
    (set, get) => ({
      // Initial data
      user: null,
      token: null,
      isAuthenticated: false,

      // Initial status
      loading: false,
      error: null,

      // Login with username and password
      login: async (username: string, password: string) => {
        set({ loading: true, error: null });
        try {
          // OAuth2 password flow uses form data
          const formData = new URLSearchParams();
          formData.append("username", username);
          formData.append("password", password);

          const response = await fetch(`${API_BASE}/api/auth/login`, {
            method: "POST",
            headers: { "Content-Type": "application/x-www-form-urlencoded" },
            body: formData,
          });

          if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Login failed");
          }

          const data = await response.json();
          set({
            user: data.user,
            token: data.access_token,
            isAuthenticated: true,
            loading: false,
          });
        } catch (error) {
          set({
            loading: false,
            error: error instanceof Error ? error.message : "Login failed",
          });
          throw error;
        }
      },

      // Register new user
      register: async (data: RegisterData) => {
        set({ loading: true, error: null });
        try {
          const response = await fetch(`${API_BASE}/api/auth/register`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(data),
          });

          if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Registration failed");
          }

          // Auto-login after successful registration
          await get().login(data.username, data.password);
        } catch (error) {
          set({
            loading: false,
            error: error instanceof Error ? error.message : "Registration failed",
          });
          throw error;
        }
      },

      // Logout - clear all auth state
      logout: () => {
        set({
          user: null,
          token: null,
          isAuthenticated: false,
          error: null,
        });
      },

      // Check if current token is still valid
      checkAuth: async () => {
        const token = get().token;
        if (!token) {
          set({ isAuthenticated: false });
          return;
        }

        try {
          const response = await fetch(`${API_BASE}/api/auth/me`, {
            headers: { Authorization: `Bearer ${token}` },
          });

          if (!response.ok) {
            get().logout();
            return;
          }

          const user = await response.json();
          set({ user, isAuthenticated: true });
        } catch {
          get().logout();
        }
      },

      // Clear error message
      clearError: () => set({ error: null }),
    }),
    {
      name: "alphamate-auth",
      // Only persist the token to localStorage
      partialize: (state) => ({ token: state.token }),
    }
  )
);

// Selectors
export const selectUser = (state: AuthState) => state.user;
export const selectIsAuthenticated = (state: AuthState) => state.isAuthenticated;
export const selectAuthLoading = (state: AuthState) => state.loading;
export const selectAuthError = (state: AuthState) => state.error;
