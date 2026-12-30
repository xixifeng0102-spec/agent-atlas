export const questions = [
  {
    topic: "请求与执行",
    text: "模型回复了一个工具名称和参数。这时工具已经执行了吗？请说说接下来由谁做什么。",
    followup: "",
    criterion: "区分模型提出请求、应用校验并执行、结果回传三个步骤。",
    path: "request-vs-execution.md",
    anchor: "一次查询实际经过哪些步骤",
  },
  {
    topic: "结果对应",
    text: "一次返回两个同名工具调用，怎样保证执行结果不会混配？",
    followup: "如果第二个调用先完成，你会怎样把两个结果放回对话？",
    criterion: "用每次调用的唯一 ID 对应请求与结果，不能依赖返回顺序或函数名。",
    path: "validation-and-results.md",
    anchor: "一轮多个调用与结果对应",
  },
  {
    topic: "重试边界",
    text: "工具调用超时了，为什么不能立刻再次执行？如果它会修改数据，你会先确认什么？",
    followup: "",
    criterion: "区分响应超时与操作未执行，先核对真实效果与安全重试条件。",
    path: "unknown-tool-and-failure.md",
    anchor: "是否重试取决于原因和效果",
  },
];
