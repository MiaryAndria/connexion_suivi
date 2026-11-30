import { api } from "./api";

export const settingsService = {
  async getPublicSettings() {
    const { data } = await api.get("/settings/public");
    return data;
  },

  async getSettings() {
    const { data } = await api.get("/settings");
    return data;
  },

  async updateSettings(payload) {
    const { data } = await api.put("/settings", payload);
    return data;
  },

  async checkElasticsearch(payload) {
    const { data } = await api.post("/settings/check-elasticsearch", payload ?? {});
    return data;
  },

  /** Pare-feux, interfaces et sous-réseaux réellement présents dans Elasticsearch. */
  async discoverSegments(days = 2) {
    const { data } = await api.get("/settings/discover", { params: { days } });
    return data;
  },
};
