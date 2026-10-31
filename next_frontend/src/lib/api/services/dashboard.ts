import { apiGet } from "../request";
import { API_URLS } from "../urls";

export const dashboardApi = {
  summary: () => apiGet<unknown>(API_URLS.dashboard.summary),
};
