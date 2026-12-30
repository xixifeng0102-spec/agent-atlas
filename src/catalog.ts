import raw from "./generated/catalog.json" with { type: "json" };
import type { Catalog, Chapter } from "./types";
export const catalog = raw as Catalog;
const documentPaths = new Set(catalog.documentPaths);
export const hasDocument = (path: string) => documentPaths.has(path);
export const chapters = catalog.nodes.filter((n) => n.kind === "core");
export const chapterById = (id: string) =>
  catalog.nodes.find((n) => n.id === id);
export const prerequisites = (id: string) =>
  catalog.edges
    .filter((e) => e.kind === "study" && e.to === id)
    .map((e) => e.from);
export const documentPath = (id: string, file: string) =>
  `content/${id}/${file}`;
export const bonusReferences = (id: string) =>
  catalog.edges
    .filter((edge) => edge.kind === "bonus" && edge.to === id)
    .map((edge) => edge.from);

export function bonusPath(chapter: Chapter) {
  const path = documentPath("bonus", `${chapter.number.toLowerCase()}.md`);
  return chapter.kind === "bonus" && hasDocument(path) ? path : undefined;
}

export function previewPath(chapter: Chapter | undefined) {
  const first = chapter?.sections[0];
  if (!chapter || chapter.kind !== "core" || !first) return;
  const path = documentPath(chapter.id, first.file);
  return hasDocument(path) ? path : undefined;
}
