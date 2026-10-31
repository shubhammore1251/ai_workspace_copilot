import { apiGetPaginated, apiGet } from "../request";
import { API_URLS } from "../urls";

export const automationsApi = {
  runs: (params: { limit?: number; offset?: number; status?: string } = {}) =>
    apiGetPaginated<unknown>(API_URLS.automations.runs, params),
  run: (runId: string) => apiGet<unknown>(API_URLS.automations.run(runId)),
};
