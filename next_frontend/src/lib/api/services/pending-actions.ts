import { apiGet, apiPost } from "../request";
import { API_URLS } from "../urls";

export const pendingActionsApi = {
  list: (params: { status?: string; limit?: number } = {}) =>
    apiGet<unknown[]>(API_URLS.pendingActions.list, { params }),
  approve: (actionId: string) =>
    apiPost<unknown>(API_URLS.pendingActions.approve(actionId)),
  deny: (actionId: string) =>
    apiPost<unknown>(API_URLS.pendingActions.deny(actionId)),
};
