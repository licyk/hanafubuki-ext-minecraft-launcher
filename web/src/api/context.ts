/**
 * The instance a management page belongs to.
 *
 * The host loads a `management.sections` frame with its instance in the page's
 * address, so the page reads it once at start and keeps it.
 */
export function instanceId(): string {
  return new URLSearchParams(window.location.search).get("instance") ?? "";
}
