# 第 04 章三轮复核：通过

日期：2026-11-17。复核人：Codex。范围：最新阶段 A 草稿的 C1–C4 修订与既有反例回归。

**结论：当前草稿通过，可进入阶段 B 同步正式教材。没有剩余阻断项。** 这是教材与离线示例的审核通过，不代表正式网页、04 面试或真实模型联调已经完成。

## C1–C4 结论

| 项目 | 复核结果 |
|---|---|
| C1 终止后状态保护 | 通过。`assemble_anthropic_stream` 在统一事件入口检查 stopped；尾随 message_delta/message_start 均不能改文本、结束原因或 usage，并记录问题。max_tokens/refusal 不再被改成成功。 |
| C2 额度与限流 | 通过。读取 `error.details.error_code`；先扫描全部额度线索，再判限速。Anthropic 消费上限与四个 OpenAI 明确额度码均归 quota_exceeded，不自动重试。非 429 初分类与未知原因的边界保留。 |
| C3 截断与参数答案 | 通过。上限数值不再被当成实际成功保证；先看结束原因再检查内容。前 14 块中断与未终止 DONE 残片已分开说明。 |
| C4 凭据与授权 | 经下述小范围编辑校正后通过。长期服务端密钥、受限凭据、授权下载链接已区分；练习的越权证据明确。 |

2026-11-17 重新核对 [Anthropic 消费上限判别字段](https://platform.claude.com/docs/en/api/rate-limits#reaching-your-spend-cap)、[OpenAI 额度错误码](https://developers.openai.com/api/docs/guides/error-codes)和 [AWS 预签名 URL 权限边界](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)，仍支持本次修订。其余未改接口事实沿用先前核验，本次不声称重新核对全部外部页面。

## Codex 本轮直接收尾的编辑

这些修改属于 Codex 复核编辑，不归为 Qoder/Qwen 的原始交付成果：

- `api-key-basics.md`：把情形 B 明确成“无权用户登录自己的账号、修改报告 ID 后，接口仍直接向其签发他人的私有报告链接”。预签名 URL 由持有者使用，仅有“另一个账号能打开链接”不足以证明签发接口越权。答案同步明确应处理已泄露链接，不能只等到期，撤销签发凭据需评估影响范围。
- `validation-and-errors.md`：额度错误码表中区分百炼与 OpenAI，避免把 OpenAI 的四个错误码列成百炼示例。
- `examples/api_samples.py`：将仍写“三个 429”的注释改为“四个”；没有改动运行逻辑。

## 验证与版本依据

- 五段演示正常退出，输出 188 行。
- **82/82** 示例测试通过。
- **12/12** 首轮反例与 **6/6** 二轮反例通过；两份复核脚本未改。这些套件有覆盖重叠，不是 100 个彼此独立的场景。
- 按未来正式布局检查 **56 个本地文件链接，缺失 0**。未把此项等同于浏览器锚点或页面验收。
- 对照已有 `.superpowers/sdd/2026-11-13-chapter04-review/round2/reviewed-draft-sha256.json`：收到的三轮交付有 8 个草稿文件变化，04.1 与 04.4 两份正文哈希未变，符合定向修订范围。交付报告称“无 round2 快照可比”不准确；快照实际存在，本次以哈希比较为准，不只依赖 mtime。
- 本轮日志、收到版本与最终批准版本的哈希清单：`.superpowers/sdd/2026-11-17-chapter04-review/`，包括 `submitted-sha256.json`、`approved-sha256.json`、`results.json` 与四份运行日志。阶段 B 应复制 **approved** 对应的当前文件。

仍有意限制为教学示例：扁平 Schema 检查器、部分 SSE 协议处理、有限错误码映射；不是生产 SDK、完整 Schema 验证库或评分质量评估。非 429 不细分错误体、重试计时/预算/重连、真实模型差异均未扩展。本轮没有新增真实调用、扫描凭据、重置进度或运行 UI/构建验收。

## 下一步

按 [阶段 B 同步任务](../qoder-chapter04-publish.md) 将批准的十个文件同步到正式目录并导出 catalog；再由 Codex 接入 04 面试、更新集成测试，验证 02→04 与 03+04→05。正式同步尚未执行，任务消息尚未发送。

**审核判定：当前草稿可交付，进入阶段 B。**
