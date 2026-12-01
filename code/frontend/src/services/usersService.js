import { api } from "./api";

/** Gestion des comptes — toutes les routes sont réservées aux administrateurs. */
export const usersService = {
  async list() {
    const { data } = await api.get("/users");
    return data;
  },

  async get(userId) {
    const { data } = await api.get(`/users/${userId}`);
    return data;
  },

  async update(userId, payload) {
    const { data } = await api.patch(`/users/${userId}`, payload);
    return data;
  },

  /**
   * Édition depuis la page dédiée : nom, rôle et/ou mot de passe.
   * `adminPassword` est le mot de passe de l'administrateur connecté.
   * Un `newPassword` vide conserve le mot de passe existant.
   */
  async updateProfile(userId, { fullName, role, newPassword, confirmPassword, adminPassword }) {
    const { data } = await api.put(`/users/${userId}/profile`, {
      full_name: fullName ?? null,
      role: role ?? null,
      new_password: newPassword || null,
      confirm_password: confirmPassword || null,
      admin_password: adminPassword,
    });
    return data;
  },

  async remove(userId) {
    const { data } = await api.delete(`/users/${userId}`);
    return data;
  },
};
