import { api } from "./api";

/** Gestion des comptes — toutes les routes sont réservées aux administrateurs. */
export const usersService = {
  async list() {
    const { data } = await api.get("/users");
    return data;
  },

  async update(userId, payload) {
    const { data } = await api.patch(`/users/${userId}`, payload);
    return data;
  },

  async resetPassword(userId, newPassword, confirmPassword) {
    const { data } = await api.post(`/users/${userId}/password`, {
      new_password: newPassword,
      confirm_password: confirmPassword,
    });
    return data;
  },

  async remove(userId) {
    const { data } = await api.delete(`/users/${userId}`);
    return data;
  },
};
