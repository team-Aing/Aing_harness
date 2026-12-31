// A full page load drops every cached view, so no signed-in state survives.
export function goTo(url: string): void {
  window.location.assign(url);
}

export function isHttpUrl(url: string): boolean {
  return /^https?:\/\//i.test(url);
}
