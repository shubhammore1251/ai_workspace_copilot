export const MAX_WORKSPACE_SOURCES = 20;

export function getWorkspaceSourceCount(sourceCount: number): number {
  return Math.max(0, sourceCount);
}

export function canAddWorkspaceSources(
  currentCount: number,
  requestedCount = 1,
): boolean {
  return (
    requestedCount > 0 &&
    getWorkspaceSourceCount(currentCount) + requestedCount <=
      MAX_WORKSPACE_SOURCES
  );
}

export function getWorkspaceSourceLimitMessage(): string {
  return `Your workspace can contain up to ${MAX_WORKSPACE_SOURCES} knowledge sources. Delete an existing source to add another.`;
}
