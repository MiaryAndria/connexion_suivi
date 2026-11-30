import { api } from "./api";

/**
 * Toutes les lectures de trafic passent par ce service.
 * Les filtres (dates, sens, top N) sont envoyés à l'API : le calcul
 * et l'agrégation sont faits côté backend / Elasticsearch.
 */
export const trafficService = {
  async getTimeseries(params) {
    const { data } = await api.get("/traffic/timeseries", { params });
    return data;
  },

  async getSummary(params) {
    const { data } = await api.get("/traffic/summary", { params });
    return data;
  },

  async getFiliales(params) {
    const { data } = await api.get("/traffic/filiales", { params });
    return data;
  },

  async getTopFiliales(params) {
    const { data } = await api.get("/traffic/top", { params });
    return data;
  },

  async getTopUrls(params) {
    const { data } = await api.get("/top/urls", { params });
    return data;
  },

  async getTopDevices(params) {
    const { data } = await api.get("/top/devices", { params });
    return data;
  },
};
