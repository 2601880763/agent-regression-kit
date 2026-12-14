# agent-regression-kit
轻量级业务 Agent 回归评测工具，支持多轮对话、工具调用与业务结果验证。
## 安装

推荐使用 Python 3.11 独立环境。

在仓库根目录进行开发安装：

```powershell
python -m pip install -e ".[eval]"
```

也可以从 GitHub Release 下载 wheel 后安装：

```powershell
python -m pip install "./agent_regression_kit-0.2.0-py3-none-any.whl[eval]"
```

## 使用

单场景评测：

```powershell
agent-eval-live --config examples/live_search.json
```

批量评测：

```powershell
agent-eval-batch --config examples/live_suite.json
```

回归比较：

```powershell
agent-eval-compare --baseline reports/baseline.json --current reports/current.json --output reports/comparison.json
```

示例配置位于仓库的 examples 目录。用户可以下载示例或编写自己的配置。

## 接口适配

目前支持：

- spring_sse：约定的 Spring SSE 事件格式。
- json_v1：约定的同步 JSON 响应格式。

其他接口格式需要实现对应适配器。


## 真实业务验收

工具通过 Spring SSE 或约定的 JSON 接口读取实际工具记录，再与用例中的预期进行比较。工单场景还使用只读业务接口，核对工单编号、所属用户和状态。

| 已验收场景 | 结果 |
| --- | --- |
| 六个只读业务场景 | 一次完整套件运行中，6 条全部通过 |
| 同一会话中的三轮追问 | 从搜索结果定位第一家店，随后查询详情与优惠券，两次查询使用同一店铺 ID |
| 新会话中的相同追问 | 收到完整的空工具记录，Agent 要求用户补充店铺信息 |






