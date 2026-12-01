import { api, refreshAccessToken, setAccessToken } from "./api";

/**
 * Toutes les opérations d'authentification passent par ce service.
 * Les pages ne manipulent jamais axios ni les jetons directement.
 */
export const authService = {
  async login(email, password) {
    const { data } = await api.post("/auth/login", { email, password });
    setAccessToken(data.access_token);
    return data;
  },

  async register(fullName, email, password, confirmPassword) {
    const { data } = await api.post("/auth/register", {
      full_name: fullName,
      email,
      password,
      confirm_password: confirmPassword,
    });
    setAccessToken(data.access_token);
    return data;
  },

  async me() {
    const { data } = await api.get("/auth/me");
    return data;
  },

  async changePassword(currentPassword, newPassword, confirmPassword) {
    const { data } = await api.post("/auth/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
    return data;
  },

  async restoreSession() {
    const token = await refreshAccessToken();
    if (!token) return null;
    try {
      return await this.me();
    } catch {
      setAccessToken(null);
      return null;
    }
  },

  async logout() {
    try {
      await api.post("/auth/logout");
    } finally {
      setAccessToken(null);
    }
  },
};
