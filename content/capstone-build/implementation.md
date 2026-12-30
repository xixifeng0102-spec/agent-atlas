# 30.4 实现一个可访问的完整流程

跑通用户入口、查询、证据组装和展示。像把档案室的试用窗口打开，客人用几张有代表性的申请单验证服务。

## 启动本地练习

下载 [research_assistant.py](./examples/research_assistant.py)。在项目根目录运行：

```sh
python3 content/capstone-build/examples/research_assistant.py --self-test
python3 content/capstone-build/examples/research_assistant.py --port 8310
```

浏览器打开 `http://127.0.0.1:8310/`，使用表单查询 A，再查询 X。A 返回来源编号 `manual-a`、版本 `v2`。X 返回证据不足。检查空输入为何被拒绝。结束时在启动终端按 Ctrl-C。

## 观察实际跑过的路径

先比较测试输出与界面响应。接着修改虚构资料版本并重启服务，确认新响应引用新版本。若保留了缓存，需要确保版本变更后命中的是新记录。按第 31 章的方法，记录缺陷时写清期望、实际和证据。

服务绑定本机回环地址，采用 Python 标准库供离线练习。跨用户身份、鉴权、存储和生产部署按第 28 章增加，并配独立验收。[Python HTTP 服务模块](https://docs.python.org/3/library/http.server.html)

## 自检

1. 查到 A 后都应检查哪些字段？
2. 只看首页可以打开，能证明提供了有效答案吗？
3. 如果要支持私有资料，解决授权后还要回归什么？
