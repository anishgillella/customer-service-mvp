/**
 * API client for backend communication.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "";

interface ApiOptions extends RequestInit {
  token?: string;
}

class ApiError extends Error {
  constructor(
    public status: number,
    public statusText: string,
    public data?: unknown
  ) {
    super(`API Error: ${status} ${statusText}`);
    this.name = "ApiError";
  }
}

async function apiRequest<T>(
  endpoint: string,
  options: ApiOptions = {}
): Promise<T> {
  const { token, ...fetchOptions } = options;

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...fetchOptions,
    headers,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(response.status, response.statusText, data);
  }

  return response.json();
}

// Auth API
export const authApi = {
  login: (email: string, password: string, rememberMe = false) =>
    apiRequest<{
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password, remember_me: rememberMe }),
    }),

  refresh: (refreshToken: string) =>
    apiRequest<{
      access_token: string;
      refresh_token: string;
      token_type: string;
      expires_in: number;
    }>("/api/v1/auth/refresh", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    }),

  logout: (token: string) =>
    apiRequest<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
      token,
    }),

  me: (token: string) =>
    apiRequest<{
      id: string;
      tenant_id: string;
      email: string;
      name: string;
      role: string;
      is_active: boolean;
      email_verified: boolean;
      last_login_at: string | null;
      tenant_name: string;
      tenant_slug: string;
    }>("/api/v1/auth/me", { token }),

  changePassword: (
    token: string,
    currentPassword: string,
    newPassword: string
  ) =>
    apiRequest<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      token,
      body: JSON.stringify({
        current_password: currentPassword,
        new_password: newPassword,
      }),
    }),
};

// Tenants API
export const tenantsApi = {
  list: (token: string, skip = 0, limit = 50) =>
    apiRequest<{
      tenants: Array<{
        id: string;
        name: string;
        slug: string;
        type: string;
        status: string;
        config: Record<string, unknown>;
        created_at: string;
        updated_at: string;
      }>;
      total: number;
    }>(`/api/v1/tenants?skip=${skip}&limit=${limit}`, { token }),

  get: (token: string, tenantId: string) =>
    apiRequest<{
      id: string;
      name: string;
      slug: string;
      type: string;
      status: string;
      config: Record<string, unknown>;
      created_at: string;
      updated_at: string;
    }>(`/api/v1/tenants/${tenantId}`, { token }),

  create: (
    token: string,
    data: { name: string; slug: string; type: string }
  ) =>
    apiRequest<{
      id: string;
      name: string;
      slug: string;
      type: string;
      status: string;
    }>("/api/v1/tenants", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),
};

// Users API
export const usersApi = {
  list: (token: string, skip = 0, limit = 50) =>
    apiRequest<{
      users: Array<{
        id: string;
        tenant_id: string;
        email: string;
        name: string;
        role: string;
        is_active: boolean;
        created_at: string;
      }>;
      total: number;
    }>(`/api/v1/users?skip=${skip}&limit=${limit}`, { token }),

  get: (token: string, userId: string) =>
    apiRequest<{
      id: string;
      tenant_id: string;
      email: string;
      name: string;
      role: string;
      is_active: boolean;
    }>(`/api/v1/users/${userId}`, { token }),

  create: (
    token: string,
    data: { email: string; password: string; name: string; role?: string }
  ) =>
    apiRequest<{
      id: string;
      email: string;
      name: string;
      role: string;
    }>("/api/v1/users", {
      method: "POST",
      token,
      body: JSON.stringify(data),
    }),
};

export { ApiError };
