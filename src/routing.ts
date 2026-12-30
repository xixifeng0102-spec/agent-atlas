import { useEffect, useState } from "react";
export const go = (path: string) => {
  window.location.hash = path;
};
export const readRoute = (path: string, anchor = "") =>
  `/read/${path.replace(/^content\//, "")}${anchor ? `?anchor=${encodeURIComponent(anchor)}` : ""}`;
export function qoderLoginHref() {
  const [path, query] = location.hash.split("?", 2);
  const params = new URLSearchParams(query);
  params.delete("unlock");
  const returnPath = `/${path}${params.size ? `?${params}` : ""}`;
  return `/__qoder_auth/start?return_path=${encodeURIComponent(returnPath)}`;
}
export function useRoute() {
  const [hash, setHash] = useState(() => location.hash.slice(1) || "/map");
  useEffect(() => {
    const update = () => setHash(location.hash.slice(1) || "/map");
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  const [path, query = ""] = hash.split("?");
  return { path, params: new URLSearchParams(query) };
}
