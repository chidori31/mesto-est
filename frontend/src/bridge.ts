declare global {
  interface Window {
    WebApp?: {
      initData?: string;
      platform?: string;
      openMaxLink?: (url: string) => void;
      openCodeReader?: (fileSelect?: boolean) => Promise<string>;
    };
  }
}
export type Credentials = { kind: "max" | "dev"; value: string };
export function platform() {
  const value = window.WebApp?.platform;
  return value && ["ios", "android", "desktop", "web"].includes(value)
    ? value
    : "unknown";
}
export function launch(): Credentials | null {
  const value = window.WebApp?.initData;
  return value ? { kind: "max", value } : null;
}
export function devAllowed() {
  return (
    import.meta.env.DEV &&
    import.meta.env.VITE_DEV_AUTH === "1" &&
    ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)
  );
}
export function openBot(url: string) {
  if (!/^https:\/\/max\.ru\/[A-Za-z0-9_]+$/.test(url)) return;
  if (window.WebApp?.openMaxLink) window.WebApp.openMaxLink(url);
  else window.location.assign(url);
}
