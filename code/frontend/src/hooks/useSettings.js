import { useQuery } from "@tanstack/react-query";

import { settingsService } from "../services/settingsService";

export function usePublicSettings() {
  return useQuery({
    queryKey: ["settings-public"],
    queryFn: () => settingsService.getPublicSettings(),
    staleTime: 60_000,
  });
}

export function useRefreshInterval() {
  const query = usePublicSettings();
  const seconds = query.data?.refresh_interval_seconds ?? 30;
  return Math.max(5, seconds) * 1000;
}
