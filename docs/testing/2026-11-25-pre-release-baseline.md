# AgentAtlas 发布前可复现基线

**基线范围** 主工作区 `codex/interactive-preview`，`HEAD` 为 `8b5552fc415dddfd59cd1fc0fe40efb6ea404308`，叠加下列五个工作区文件。基线捕获的是尚未发布的方案 A 候选版。提交、标签和推送均待授权。

## 工作区与私有站口径

`store.ts`、`routes.test.ts` 和迁移 SQL 与隔离副本逐字节一致。主工作区在 `memory-db.ts` 中将时刻归一限制在时间戳列并保留微秒精度，`store.test.ts` 比隔离副本多两项对应测试。原有并发、旧字段保留、令牌不落库和冲突后重试用例均保留。以下对应 [私有站记录第 1–10 项](../../../agent-atlas-testsite/private-test/LOCAL-VERIFICATION.md)。

| 项 | 核对结果 |
| --- | --- |
| 1. 迁移形态 | 文件仅含 `ALTER TABLE app.learners ADD COLUMN write_version integer;`。列可空、无默认值，也无 `IF NOT EXISTS`。私有站已应用并回读。目标库需先确认列尚不存在，未知结果先查状态，避免重复应用。 |
| 2. 发布顺序 | 新函数读取 `data,write_version,updated_at`。需先加列并回读，再发布引用该列的函数。私有站已按此顺序完成。 |
| 3. 旧行与并发 | 私有站验证了真实旧行条件更新。无行走唯一键插入，旧行凭原始 `updated_at` 写入版本 1，后续按数字版本条件更新。所有成功更新的时间戳递增。同毫秒只写入一笔、陈旧写入被拒、冲突后重读的证据来自本地用例。 |
| 4. 时间戳比较 | 私有站证据显示真实网关按时刻比较。主工作区内存替身保留 SQL 空值与时刻比较语义，另覆盖微秒和普通文本。 |
| 5. 请求归属 | Qoder 第八轮日志对照已记录私有站 POST 的归属；本轮引用留存证据。 |
| 6. 账号条件 | 私有站环境变量由用户配置。第一次云端写入使用站主账号。还需一个非站主、非项目成员的第二账号做撤权实验。 |
| 7. 数据库隔离 | 第八轮记录了两侧独立数据库及同一 owner 在两站的不同记录，私有站的匿名访问也已验证。 |
| 8. 旧标签页写入 | 普通访客仍待演练。已有记录显示站主即使在 `private` 下也能继续写入。 |
| 9. 在途请求 | 停止接受新写入后，需要测正在评分的请求何时结束。当前没有实测排空时长 T。 |
| 10. 回退 | 当前生产前端和函数无法从现有源码完整重建。此基线只固定方案 A 候选版。 |

## 构建记录

- 环境为 macOS arm64、Node 23.7.0、pnpm 10.28.2、Python 3.11.5。使用主工作区源码的临时副本，排除本地环境文件，以 `pnpm install --offline --frozen-lockfile` 安装依赖。最后一轮同时清空了继承的环境变量，仅保留执行所需路径等变量。
- `pnpm test` 通过 10 个文件、109 项测试，其中 `store.test.ts` 13 项、`routes.test.ts` 22 项。SQLite 有既有实验性功能提示。
- `pnpm build` 通过，打包 31 章教材，仍有既有的分块超过 500 kB 告警。三次构建的完整 `dist/` 与 `functions/atlas.mjs` 均逐字节一致。
- 复验时从同一 Git 基线和五个改动文件构建，使用相同锁文件和工具链，再按文末清单核对每个资源。清单可另存后在仓库根目录用 `shasum -a 256 -c <清单文件>` 核对。

## 与生产指纹比对

生产指纹取自 Qoder 2026-11-25T09:03Z 的留存样本。本轮核验本地留存文件与原清单一致。

| 资源 | 本地候选文件及 SHA-256 | 生产留存文件及 SHA-256 |
| --- | --- | --- |
| 入口 JS | `index-JHejnFkr.js` · `1d6ced3efd1a5e286ab4059d90f78f8b83250d677f20b6ecc33f95baab0f0616` | `index-BvRtjVx9.js` · `2b0c9702f8f5c4e9dc60829c31ea0cd5f7522e4c61940f3cb47e538365974bcc` |
| 入口 CSS | `index-qhEmGZP2.css` · `d160bd904d81d39a43547ab131bb7be6fde6bd2fd359d7342d2a553422a4b8b5` | `index-B0iiVu6o.css` · `b01c1950c1e7a4a0a18d6951a278319c0ac0d28a444a8312f13aa551bfb0f255` |
| 构建运行时 | `rolldown-runtime-COiEfhsA.js` · `174e7e98105b02138bee9b4c62dfc8a01980db395f9e6c916db999c091115562` | 名称和哈希相同 |

**与线上 `index-BvRtjVx9.js` / `index-B0iiVu6o.css` 不匹配 ⇒ 线上版本不可从当前源码重建。** 本地构建的 `index.html` 为 623 字节。生产留存的 HTML 为平台注入后的 57,665 字节响应，入口身份以 JS/CSS 指纹核对。根据 Qoder §8.6，旧函数的可部署包仍未找回，生产发布也就尚无完整的已验证回退路径。候选标签只能固定候选版源码。 [Qoder 原始取证](../../../agent-atlas-testsite/private-test/SITES-RESULT.md)

## 待批准的 Git 命令

建议标签 `agent-atlas-0002-rc1`。提交仅纳入五个代码和测试文件，授权后才执行下列命令。

```bash
(
  set -eu
  cd ~/Git/agent-atlas
  test "$(git branch --show-current)" = "codex/interactive-preview"
  test -z "$(git tag --list agent-atlas-0002-rc1)"
  files=(
    server/sites/store.ts
    server/sites/memory-db.ts
    server/sites/store.test.ts
    server/sites/routes.test.ts
    server/sites/migrations/0002-learner-write-version.sql
  )
  git add -- "${files[@]}"
  git commit --only -m 'fix(sites): support nullable learner write versions' -- "${files[@]}"
  git tag -a agent-atlas-0002-rc1 -m 'AgentAtlas migration 0002 release candidate' HEAD
)
```

推送待批准，目标为 Gitee 的 `origin`。确认待推送历史后执行。

```bash
test "$(git remote get-url --push origin)" = "https://gitee.com/PlonGuo/agent-atlas.git" &&
git push origin 'agent-atlas-0002-rc1^{commit}:refs/heads/codex/interactive-preview' refs/tags/agent-atlas-0002-rc1
```

旧标签页和在途请求的逐步动作、读数及授权见 [私有站切换演练清单](./2026-11-25-private-site-cutover-drill.md)。

## SHA-256 清单

锁文件、五个改动文件和随构建生成的函数包。

```text
a89880ee2d01de13d7cf12fb18156e1fa612c65b42d5f11a681002e23ee71c55  pnpm-lock.yaml
390541e888804154f26d802983866d34aef0cf186b3a3d7c886cf3ec1833d19a  server/sites/store.ts
e96ef717967bdba8482cbf29e2e322f9134875e99d35afa3ed982e52a914d705  server/sites/memory-db.ts
8ad1c2f1fc4f187e65b8755a9ffe79024654aff9342818a8f7acd6c7850122e2  server/sites/store.test.ts
4d3b2f2a20637911b22c8deb5b694830e294379ba736bf5ab6e07c704377c712  server/sites/routes.test.ts
e5c4e70e71c3fd80c52e7ac169c67346b537186f2072361a55a566b42c1e736d  server/sites/migrations/0002-learner-write-version.sql
006fd84f8b65edd0bfbfc13594b1f6c3dac5ae019d4b4454abcc0d90c0fd156d  functions/atlas.mjs
```

`dist/` 共 132 个文件，路径相对于仓库根目录。

```text
baa4333d90039ce11f5047e480e5932a8c1b1907eba60b3c2da65e99acc1a851  dist/assets/ChapterDetail-DElW0mPp.js
13fe3d434a515dfb02cf2526ad5331b04b8944fa7c8cfc58f917036ebb46122b  dist/assets/MapPage-CXQU5Iod.css
68671a8104efc155ddeb8cc09fdb077e56b74b9eec4146f4619a107936cff7c6  dist/assets/MapPage-wC5x7Tsq.js
c14ceb9bacb6ca42fc5549f065d4e0323e02269e40c804c9c5fd374cd292e68b  dist/assets/ReadPage-DJcOE052.js
6b8c6afb33cde0d5273ebdbdda2ce906593db68a146b6f9ce3780f3db846847e  dist/assets/abnfDiagram-S7VZAUFO-TTP6NNck.js
2ba2ac51de842f52647224c3aba2762595f5fae82e32cdd1af42c34a3ae17193  dist/assets/agent-frameworks-CyktNknL.json
f4cb59e7cd0e7ac424702a7fe36b602b3ca45b3bf755a40a9a7846c3dfb768dd  dist/assets/agent-loop-BKuriTvp.json
6b85c5f7f393b03a029aae7866808fd0b95d59024ddbd6568fb4a168603897a4  dist/assets/agent-overview-3Yc8usaw.json
f4fc0c0c1fab0cc3443bda847a7ef885c9041f484374affe9015a32560336722  dist/assets/architecture-WOLXFQ4H-Dfug03cL.js
a680851ef9037913759ca78f282742837aa92aa959951ab1f2ef93fe7669ea93  dist/assets/architectureDiagram-YGSQEFNW-DujKbagA.js
ce0b4f17350ef452518e814b7622f880382f5f2c7b9aafc0b18a793a7fd43d7a  dist/assets/blockDiagram-APKKGZFW-COjP8quY.js
301d9dcf1f10a51112d6dda2f88d81826469ff97ca307b23d793a8676521121e  dist/assets/bonus-BJZJ8bq0.json
ee1b4edc7596a902c85ed89d5c7ae72eeb0939150ac15a0311352eadf921b4b9  dist/assets/bpmnIcons-APHXDYXF-C0jbCElo.js
5a0223c72af83865b805e86e0f1a35f91484b27fdb2ef726d3c6850ba71329af  dist/assets/c4Diagram-KJ2TOQU5-DRwy1L3v.js
6e5ff6e7a14f67211be9eac93a7d9de42ca0d6622799784fc9b9b2a6db4f9163  dist/assets/capstone-build-7AR3o-su.json
0fd0f540cc07b431236bf508530568e1daf6fa70edfe620a8b330e57238ba460  dist/assets/capstone-diagnose-Cz5GN8cQ.json
675dd6cbaeea3bf091ba6afb397cf4c3debf6b66cc7bee6d115d87fa831e05fc  dist/assets/chunk-2Q5K7J3B-C1jixKkw.js
cee7c98f98440b1fbf0548b756d421097642c784547b835515f1124b9cdd4351  dist/assets/chunk-5VM5RSS4-ZNzvKenW.js
d7d1e5ae00641013a156c0b2a59da4390aecfe0b356228282ca537907f48b6fe  dist/assets/chunk-6MUBBAK2-CtO94rjV.js
cb06fee8947bf1e47966f42f824f9b2a59515486ff3f51e514414f447b6874d3  dist/assets/chunk-AXFCVDMN-DlELGdP8.js
46eb426310a4d3fd0e822afb00d306b6b6a39cfdf141e897d616e3de32b6cc14  dist/assets/chunk-BG4553SI-DfAS00CE.js
d99f9acd8ab0386129b451ad79db75247c1cb371368971926c9906c9f93fd6d2  dist/assets/chunk-DQASFODM-Dba6qZ9u.js
22510db79bf4267465f9431ff41620d6cdd1f3778179b0402819c9f75edbb6e8  dist/assets/chunk-DUW6YSOI-Dgx8z5s3.js
6deec00e8f70b134ed62f248a47c6431cfa9e41c5bf3aa141ed80e628725793e  dist/assets/chunk-HFQBQIA3-BV_UGGba.js
9ef2dc3eac1cfcec79acc9e2d21b546b3007482f6f67953492e76710abb2ba71  dist/assets/chunk-J5ZVWO5B-oDCd-gWO.js
11e56beaf2526e7304036d27b4e083ed68ced60066faded0e683115da3dfa099  dist/assets/chunk-JWPE2WC7-DVXcaiue.js
a5a34ca87c38912897dbb988e04d877a1bf66ce42d19332f28c253e776d71fe9  dist/assets/chunk-KQLB2F66-B3Ws4wFQ.js
7d8b791f5ff4a6398052d392dc279af0d4cf827ebb5d2a84ffa1249e1803a40b  dist/assets/chunk-KS47KZWR-Dw2a0qpJ.js
1eb57b84dc77659acacaf6699328edba75abb96287b13ae6c29de15997323135  dist/assets/chunk-LEVMRMFU-CM9v3tcW.js
adca0617d1b709cf073c69974be9dcb51d9a4fe69747de80f590790853ee23ee  dist/assets/chunk-M57EVK23-BbgaGcy5.js
a03384044fc63eb1ca03df46c07cb14a1c17c6ffca7d7f7ded05576ead9ae280  dist/assets/chunk-NGNAAXSQ-DI_UYJZ4.js
95960d5bb0d432faf65b8b1f909c954ba3464ba59735c6f7b7fbf1cfc10a9424  dist/assets/chunk-OY52VR5R-DdksJrce.js
8d65599054538566c7f76462c696f1daa2413721badb783e167fa03a10af360d  dist/assets/chunk-QB3YPZ4I-DdsUV4Ca.js
7b2238fd3dbba4d51af999f05d60edea8bf4b86680f9d5236f036306499797d9  dist/assets/chunk-R3KSYZAL-iZ_n2rca.js
85f45203199a4f2e7a33fe31484369ec13d4f77d803cecd43273b01eacd1fbd8  dist/assets/chunk-STOXU5M4-wuCFlNU-.js
5b75f75f3ab689bcae67192a029527e7f346a102d2f854a785d0508f82309e11  dist/assets/chunk-TU62E6Q5-CYHyJXc4.js
24c2805ce40656e7ea3ffa506a3692a7b4e771c5e80186e53540a19a0efbf561  dist/assets/chunk-X3CZISLH-BW6uUDd5.js
adf9c27330960119852bc02b4076da66ccfc1323fe8e664791adcc5e07fbd6b1  dist/assets/chunk-X4PVCEUW-JIQWEvM8.js
9f069174a250b4e8a3a5e278570411c8012198b3a35a6a5b01f24db17de2f290  dist/assets/chunk-XXDRQBXY-BWnwYJih.js
a74e3669f356ad0d67cc5232f1e0f62ff4544fdb8e7057cf9a5001a0ea6fc2cc  dist/assets/chunk-Y2CYZVJY-DsF7k-Jl.js
044020181133dd1c4fe4e6d66700f353a404877bc07d85ea905543c9cad55e8a  dist/assets/classDiagram-v2-L25IHNXF-QNybI7gU.js
057aea5f65c0fe0107ddd4a2c7dd13a598b7389190a4d9ee510777a88b08fc08  dist/assets/context-engineering-Cdqdhs0t.json
266df850cd04875e224b49dd8a8a695c24acfaa051f2c635ff3eebc7c5ac79be  dist/assets/cose-bilkent-JH36ORCC-o1CbsN3_.js
ca6d01315ba65c536d58bbafc6ccdaed73cefc7de1e70343eaf50f7e7d88abd8  dist/assets/cost-latency-model-strategy-OaRLcZDT.json
3bc32ae3511dd3db8a0d98b875f2096a6d4f9bc741cbdc46209485b4430ae6c5  dist/assets/cynefin-EF2NZ3EQ-C_8f4Hkc.js
12c39a878d099de950fb8a5324287bb2486a334c016887b35cfe1b71d6e0b3aa  dist/assets/cynefinDiagram-L36ESFBY-C3kaFRzj.js
6f59a93d9559cc2099714514668ced4eed55a971ce973193339c39be9327ee2f  dist/assets/cytoscape.esm-nTrd5EVq.js
820b9df2af08b0e5b789b7b57339e9a9c5cfc5998938af8a50cc87fe85f124df  dist/assets/d3-interpolate-DpQIiboQ.js
9c90be8925e48d2f9a0b91c0284409819b41413fb7360296481df5d224f519cd  dist/assets/d3-scale-DEM7oMS9.js
443bee2101fce2880de52cf659f90709f50cd46f31daa90adad9f6ffddd9f01f  dist/assets/d3-selection-C99T4y4O.js
056ac5eb45d64636f5889f6db5ce639cb7e67a5ec113a64f0c84a97bc988e596  dist/assets/dagre-SPEB5RXH-wmdaltYE.js
8bb5e4c8560607f6233966669398d35be17a06ccd1570b1bd014de8c31917a13  dist/assets/deployment-hUiMWhKC.json
02439b09efa3509857d9a538c629f784877ca1c7e2bcf271bc78b567e50dc198  dist/assets/diagram-3B7GL73J-DlxgFCmm.js
2a4b3b9ced771e4288a679514fdce917666b2827ddc704593b9822f76c2deba4  dist/assets/diagram-DNEMPZML-z2JIh80K.js
45be0d778b722cddbbf6d0391ba2005ba2f11f52459e18d16426cea812717d59  dist/assets/diagram-L3MUGCDN-BSDrcGKE.js
39231b4a7d5d625f74c83425b22c16248e922d7d4ff2b970f9b4766e13181838  dist/assets/diagram-LA4NIPWU-Da-GrYRr.js
bab44afd5219c6ac8da3b4d99dca1e58ca40648c056aa24eb67672fe770dca81  dist/assets/diagram-MHCOC4E2-BNUCvp1f.js
de825ca4368375acb5e60292630840afa2ff518b3d28692f55279e9ef0a2ea32  dist/assets/diagram-XPFHEONP-CQxTFrAi.js
062ab2dbf6eee67820435a329afc89de694046cf83db911f69fa88a027611453  dist/assets/dist-DdXDFcej.js
60aab115e31b1432e522510569bde8ee8a8bdd5e5156517f6fb86a91faf5aa2b  dist/assets/document-ingestion-Dbor55M_.json
dafa11cf8ec557bb71a37eb36176f25943f72a6e72f391b2c5dfae62063099ae  dist/assets/ebnfDiagram-UZSYDL2S-BPi9bSAd.js
4eac1cb2cb6d6768c515297953a8ac763954426b919c5cec62303553b26b6380  dist/assets/elk-XV6XMXQE-ls69LU_1.js
c275cde8154ed8ec31c8d78a9093527b460ffe79e58672bb82c77265ae05ed64  dist/assets/environment-execution-CUsdCXLU.json
6590df1e1983113fbb7630a5607e2ef310b6e72f767c1585bbbf12abedd0bb81  dist/assets/erDiagram-EYBAPDEH-xDGEEg9E.js
e20eb33089862b245d73b24af903bfd5af392b1fdadb7b0ae224d0d376f9749a  dist/assets/evaluation-D3mc47Mm.json
d154a415f0b240059e9fff91375de495ac332871ae1355a87b9026297bc68b9a  dist/assets/eventmodeling-K75KTNOO-DZEMWCHz.js
69fe4007322171ae2752d496af2e0987fe48913886827b5016b63f5deeecac4b  dist/assets/flowDiagram-MALGAFMO-CfzI0mY9.js
c74e072f081a550603365805ab463cc9ecefd960dee9cf93d0f6dd8c7268d092  dist/assets/ganttDiagram-23REXITY-BkKJdNss.js
0fdf0fed18f5d0b4b16b2818c8d09af793ff64b9e5b71553bb3345e3b72c79db  dist/assets/gitGraph-VSP46ZUC-nOB85-ao.js
c5e6a765b35f5f578fd24f79921ce1ae63dcfe65603ac16a1b9b8d04810c55ea  dist/assets/gitGraphDiagram-STJD7YCW-NfRwdRWm.js
6afce81d54f184820fad5ed0c9fa2dc42acc6e0cd0fd8fbcb0568dafc2cc7ab7  dist/assets/graphlib-DS17s2tU.js
ffddf0308e4d74a9e68387005c70917b656e15eccca2819fef30d516a31a10a4  dist/assets/human-collaboration-ux-CVeCBVrv.json
1d6ced3efd1a5e286ab4059d90f78f8b83250d677f20b6ecc33f95baab0f0616  dist/assets/index-JHejnFkr.js
d160bd904d81d39a43547ab131bb7be6fde6bd2fd359d7342d2a553422a4b8b5  dist/assets/index-qhEmGZP2.css
4b6e4a277e99b6c5195fbbe85bad8029f2fe35853280e8567a018f3cea6ad800  dist/assets/info-OHQRW6UA-BONzExmM.js
c7a574800bb3a8097a035277ec0a0d4505b0a0e7efba1cffd94f151dbadf12db  dist/assets/infoDiagram-KBXO4MBG-DM4wtccb.js
e3e6a65a602a393168122e9299afdfa8af49be951c7145509c4624da82a5e15a  dist/assets/ishikawaDiagram-M35NCXHK-GLv6YB0_.js
94c078965fc9de1fdb3ac7c45ae12192543439e87e95e202df450577d09c6c61  dist/assets/journeyDiagram-OPLOXDXO-D2DIUcmg.js
53694f4dc2227e6d101386c52a9f15d329ce86a1c9b01bed0368dadcb9aa6558  dist/assets/kanban-definition-BZKZHSQY-C1I9ODbZ.js
da82c2c584f52352d0e9fc5ca255483ac8ddf12968c1321bb6245b74a32d32b3  dist/assets/katex-MEuSR36T.js
2861907c60788fc59f2e287c42713992b7c52077e5df46be16e73691c86686e6  dist/assets/llm-foundations-X2BrZaSd.json
2aa2014624ab9b6e3cef899a81f08c25937772975a67a39ef48051ebe415f846  dist/assets/long-term-memory-rLpUtpO4.json
df4712c03b7f7701da2f3103102c6be91defe186f00914527df5975c7c41fe73  dist/assets/mcp-client-TjsZLC1h.json
4cc8e0e44f4f73a37868d3e93d6d41fe8c9255deb8d0b84fef259b3c5be0be85  dist/assets/mcp-server-CZiB23kT.json
16e6ddd4b70891c645b398294b72d131874df248ef9dcf65e1ca51ad09511c12  dist/assets/mermaid-parser.core-O3-ClB7R.js
eda672d9b6e7f012bd49244f65f98ae220bf3bc5b626fa1cf5441d652ef3c5e9  dist/assets/mermaid.core-BzHRgO1s.js
877a6e5c4fae0cb0060982e988af9a6a729451ff0faf93dcedbef4575857fff0  dist/assets/mindmap-definition-I2QAS2VK-CyjS7Rsq.js
b0d1880ac4d92290166388b04ce01e3b236f54a290d0cf824f630b899901b47f  dist/assets/model-api-structured-output-DvL1pNcn.json
cfd1f4406327284797092ea5f581f4e3addfd756f3c0ca5f63cfd6fd260ff123  dist/assets/multi-agent-3wCV0tq4.json
53264cd3ce13bf94d356c4a53f36d688b29921cf5f46332b115e38f7204ef94e  dist/assets/multimodal-realtime-D-aDYB_a.json
13f4b1d958fbab05bfd6fd2b07c350c0575e425d9a41d040c39a7b9cc3ca1765  dist/assets/packet-JDAUHWVQ-DVUOo5yy.js
7b0382a23f271f5f350dc021644a8e3773561012fa81b7daceb58f43fd00732a  dist/assets/pegDiagram-FD4XPPHP-XIDLoePD.js
65c067280944b04aa4d9c2f984f9e3af1307c1569f0cb828ccac916688193d3b  dist/assets/pie-XZMESJXO-D_fpMuex.js
36fd644fd0ea159ddf0a4d3cc31895b7f2db11e5c8ad82916d6ebe62eaf57a39  dist/assets/pieDiagram-J4AKIIQI-B7ZQhAJ_.js
5967cf88030645b93405d41f6e77f9783601cfe3ea972d7879fe4dfce6424849  dist/assets/planning-reflection-DkJVTFru.json
ecaa09108cc844bcb7bee63e2d8793c809ab1cf9967442e452f44407f9bb539a  dist/assets/prompt-design-Co9LJm0G.json
4c1202c19b2b624db88b2217c10043cf5842bb6874773442abc01b7fe8952f16  dist/assets/quadrantDiagram-XTYBLID2-CKlxlK4g.js
a5c6925880ac97b55cffc89acbc73ff4abc2eb419ad726bcb302e80f3bce3f5f  dist/assets/radar-ABXABTNO-Cq0X5zg2.js
2829e8a158182dfafa6b9d23a6c5238b5d0e07f9677587082f448e0ce31a8645  dist/assets/rag-Bkoi1a4-.json
155fffe945101327eea4d761e7782b13e2dbb20971d1028da53dea0b7b4cd2b7  dist/assets/railroad-I3PHUGI6-YJPiai6j.js
afafac9ce9d5bb930a687ce8256c54a86ce40c363921a70d6c878c389f38549c  dist/assets/railroad-abnf-LNEFI6M7-CJzTnTFA.js
158994a30d49fbcf67fbde9be7cf97171a6dd9aea1c1afbf2788914693742cee  dist/assets/railroad-ebnf-DWYD2UWJ-BcrAbywe.js
e8b37b998ee611dd23c3fcf9663c5419ce9bc58c9c4c764a5b6def706ca5779f  dist/assets/railroad-peg-JR7BVNR7-f3rieMyE.js
2bb232e906cd87878943b49836daf0c9d961144987d86922a2c37fd547d8c494  dist/assets/railroadDiagram-MRQ6NCDL-Dk7yDlBf.js
e23f87e3507159f096150fdee991aea8ca57cfdc22d8e9d7c19be94c104b68c1  dist/assets/reference-CH2Ab8vV.json
e0022c22446ae88a8e2a9c8f4f6813deccc603ef75e1cf275e75d027610c29ac  dist/assets/reliable-execution-C9qbCEbJ.json
a7cc697ca7e644897116b25d56a6acd7fbcf6d5eaf75b570b4cacf60e5f2f5d5  dist/assets/requirementDiagram-Y7LWUY3S-CQWbMjVL.js
80bde09b9ab6bff80f04db44468d85277182d664465ebd1025fe12027e1ce30a  dist/assets/retrieval-basics-Dr_FaA5t.json
855ea0fa9db951100fb59adac079fad358c5c7bf8ffa94c92b04291ca4187de2  dist/assets/retrieval-optimization-RMD-l66V.json
50ccfd269c947f74c52432ea2aba703b4ee43ae42b3404ae56bd12828c7afb87  dist/assets/reusable-skills-1QBbFY74.json
174e7e98105b02138bee9b4c62dfc8a01980db395f9e6c916db999c091115562  dist/assets/rolldown-runtime-COiEfhsA.js
ef405c5eaa3316c75428f63ec698e39993bdcc2da358dbc7ebd355d18901f63f  dist/assets/rough.esm-Dy-Kn_BL.js
26da0126c5397d67dd3db088256c63154675e4498837e13e79f087ba3d3a4658  dist/assets/sankeyDiagram-WGJFYUXA-D-K45v3Q.js
ae4ded310bab20a4190862a54857dc9ba5c2310dd3b8ded370b7e8d434875f59  dist/assets/security-permissions-qND_ugq4.json
9b1b9c64c959ff841b43a68ca96b8468dd2fe6921a43ced2e296d494c9f95a47  dist/assets/sequenceDiagram-5NDRBG5M-CgIlVwMY.js
456848c77dd0793989c61c2f6bbee16536bccf498e28da6ee9c586c7ab29bf6c  dist/assets/session-state-C65eODO2.json
43cda9dafa717894de5c07b396319d09d8704c534f1ca4c529736e4b03bf26b5  dist/assets/sizeCapture-INFHLROL-3uHXrFqA.js
47d1ef7cb526b1645205c293b7bf4226fb2d8f0f9bf44955a4954f40c908b5ca  dist/assets/state-machines-workflows-ZPNr15M-.json
9708b79fc882aa2ad9d299b5dbd316abf4e1facc08b2e2a25d69145a87b00bd3  dist/assets/stateDiagram-v2-FJ4FJNEA-Cs4laefP.js
e80ab2e68db70951b75b8bbdd0febef7a35947552c28a3ecae97536f0e708198  dist/assets/swimlanes-UMQ2AFYF-Ia1OIBgc.js
d47de96b96867059be464f98b56834e2608f3e31fb53f3a80bbacdd72652e687  dist/assets/swimlanesDiagram-OMPLPG4O-CYLYGXpo.js
f08ceb2dd2de4182184842d336d431ae75117d9e1f67212252ea1842c9ed609a  dist/assets/timeline-definition-SEUHKTQE-DUeJWdHN.js
f5b5d0239570c8a6de7f78c7aa302762448f8b58cf62d46bcdbc00b48c2d6d33  dist/assets/tool-calling-kxvt08DC.json
1c36405e059ae33d70b58616a2b5e3bb980bf04f551a0cfc09472f7bf4b9193a  dist/assets/tracing-debugging-D6UlqMAw.json
b7e9fb7551f26f91836bb4457e7dd7ad885708167ea5379e9ac27a8eb924712c  dist/assets/treeView-D4JQ5SDB-BDwDGFYJ.js
8aae680d68d3069029b572360220c35e3fd354005259aefcd055f7e866308fa5  dist/assets/treemap-SAJKECNS-CxfJm5ZO.js
5ef4e291e38615e23aab122667084271199d2494b287136a582de87de964bf34  dist/assets/usecaseDiagram-AFA6YXN4-BD1z0awG.js
ad13ed22cebd242fe4b53376d363e165ef7f4f7ed6292e6a124ba4b247ac0c1a  dist/assets/vennDiagram-NNMJR3RB-BBzmFjSV.js
bca13bbb2305049498b9769a054762ed1547485294cd59084195ad1aa7110f2e  dist/assets/wardley-7MLQ67FV-OdUcUh-J.js
c6641ec874e1159c133503cb0d76b64f9bb0714f6fe115ea3d018157b93b5762  dist/assets/wardleyDiagram-S7YFUSEH-C7uPcO0V.js
a1ebcf8a36f15bb7f580eb6434b0e6fcaf1adb897d0362cb275d1e1746ffe1b7  dist/assets/xychartDiagram-GGNKY7IX-KHNlm6vt.js
af4a2bdfe3048b3783bdb1689b2111072a6bffaba055247556a2e1a7af22964e  dist/index.html
```
