import { documentPath, prerequisites } from "./catalog";
import type { DemoState, Session } from "./types";

export const concepts = [
  {
    id: "response-validation",
    name: "响应内容校验",
    aliases: ["响应内容"],
    definition: "先确认响应可解析，再核对字段结构，最后检查业务契约。",
    owner: "model-api-structured-output",
    references: ["tool-calling"],
    path: "validation-and-errors.md",
    anchor: "第一组内容检查的三步",
    assessmentPoint: "validation",
    resource: "https://json-schema.org/understanding-json-schema",
    resourceName: "JSON Schema · 官方指南",
  },
  {
    id: "tool-call",
    name: "工具调用",
    aliases: ["工具调用"],
    definition: "模型提出工具名称和参数，由应用检查、执行，再把结果交回模型。",
    owner: "tool-calling",
    references: ["agent-loop"],
    path: "request-vs-execution.md",
    anchor: "一次查询实际经过哪些步骤",
    resource: "https://platform.openai.com/docs/guides/function-calling",
    resourceName: "OpenAI · Function calling",
  },
  {
    id: "call-id",
    name: "调用 ID",
    aliases: ["调用 ID", "tool_call_id"],
    definition:
      "每次工具请求的唯一编号。把结果绑定到这个编号，多个同名调用也不会混配。",
    owner: "tool-calling",
    references: ["agent-loop"],
    path: "validation-and-results.md",
    anchor: "一轮多个调用与结果对应",
    resource: "https://platform.openai.com/docs/guides/function-calling",
    resourceName: "OpenAI · Function calling",
  },
  {
    id: "validation",
    name: "参数校验",
    aliases: ["参数校验", "验证层"],
    definition:
      "执行前检查参数是否齐全、类型是否正确，以及业务上是否允许。格式正确不代表可以执行。",
    owner: "tool-calling",
    references: ["agent-loop"],
    path: "validation-and-results.md",
    anchor: "先解析再验证再查业务数据",
    resource: "https://json-schema.org/understanding-json-schema",
    resourceName: "JSON Schema · 官方指南",
  },
  {
    id: "authority",
    name: "权限边界",
    aliases: ["权限边界", "授权"],
    definition:
      "应用根据用户已有权限决定能执行什么。模型的建议不能给自己增加权限。",
    owner: "tool-calling",
    references: ["agent-loop"],
    path: "read-vs-write.md",
    anchor: "模型可以建议不能给自己授权",
    resource:
      "https://owasp.org/www-project-top-10-for-large-language-model-applications/",
    resourceName: "OWASP · LLM 应用安全",
  },
];

type Concept = (typeof concepts)[number];
export const conceptDocument = (concept: Concept) =>
  documentPath(concept.owner, concept.path);
export const conceptsForChapter = (chapter: string) =>
  concepts.filter(
    (concept) =>
      concept.owner === chapter || concept.references.includes(chapter),
  );

export function rememberChapterGaps(
  state: DemoState,
  chapter: string,
  session: Session,
) {
  const missing =
    session.outcome === "passed"
      ? concepts
          .filter(
            (concept) =>
              concept.owner === chapter &&
              session.feedback.some(
                (feedback) =>
                  feedback.path === conceptDocument(concept) &&
                  feedback.anchor === concept.anchor &&
                  (concept.assessmentPoint
                    ? feedback.missingPoints?.includes(concept.assessmentPoint)
                    : feedback.status === "unmet" ||
                      feedback.status === "insufficient"),
              ),
          )
          .map((concept) => concept.id)
      : [];
  if (missing.length) (state.chapterGaps ??= {})[chapter] = missing;
  else if (state.chapterGaps) delete state.chapterGaps[chapter];
}

export function prerequisiteStudyHints(chapter: string, state: DemoState) {
  const required = prerequisites(chapter);
  return concepts.filter(
    (concept) =>
      concept.references.includes(chapter) &&
      required.includes(concept.owner) &&
      state.progress[concept.owner] === "passed" &&
      state.chapterGaps?.[concept.owner]?.includes(concept.id),
  );
}
