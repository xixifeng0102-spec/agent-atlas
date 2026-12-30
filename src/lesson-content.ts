export type LessonDocuments = Record<string, string>;

const lessonUrls = import.meta.glob<string>("./generated/lessons/*.json", {
  eager: true,
  import: "default",
  query: "?url&no-inline",
});
const loaded = new Map<string, Promise<LessonDocuments>>();

export function loadChapterDocuments(
  chapterId: string,
): Promise<LessonDocuments> {
  const cached = loaded.get(chapterId);
  if (cached) return cached;
  const url = lessonUrls[`./generated/lessons/${chapterId}.json`];
  if (!url) return Promise.reject(new Error("未找到教材文件"));
  const request = fetch(url)
    .then((response) => {
      if (!response.ok) throw new Error("教材加载失败");
      return response.json() as Promise<LessonDocuments>;
    })
    .catch((error) => {
      loaded.delete(chapterId);
      throw error;
    });
  loaded.set(chapterId, request);
  return request;
}
