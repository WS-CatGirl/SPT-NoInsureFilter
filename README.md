# No Insure Filter（服务端 mod，SPT 4.1.6）

[English](README.en.md) | **简体中文**

启动时改写物品模板表的 `InsuranceDisabled`，让**所有钥匙**、**所有带储物格的容器**以及**显式清单里的物品**在客户端投保界面上不可投保；同时清空档案里已有的保单。

---

## 这个模组做什么

- 所有钥匙（含 mod 添加的"克隆 + parentId 指向钥匙节点"的钥匙）→ 不可投保
- 所有带储物格的容器（背包、弹挂、安全箱、箱子等，排除 0 面积的纯展示件）→ 不可投保
- 容器内容物的模板（`insure-targets.json` 里的显式清单）→ 不可投保
- 档案里已有的保单 → 启动时清空（`InsuranceList` 落盘清空 + 内存保单重置）
- 只改 `InsuranceDisabled` 一个字段，不写 `items.json`，不碰其它属性

## 仅服务端，客户端无需安装

这是一个**纯服务端模组**，没有客户端组件：

| 证据 | 说明 |
| --- | --- |
| 目标框架 `net10.0` | SPT 服务端插件框架（客户端是 Unity/IL2CPP，不走 .NET 10） |
| 只引用 `SPTarkov.Server.Core` / `SPTarkov.DI` / `SPTarkov.Common` | 全是服务端程序集 |
| 无 `BepInEx`、`Assembly-CSharp`、`Client.dll` | 仓库里搜不到任何客户端痕迹 |

**客户端什么都不用装**，原版 SPT 客户端即可。服务端在 `PostLoad` 阶段把模板表内存改好，客户端登录时通过 `/client/items` 拉到的就是这份数据，投保界面读的是同一个字段。同一服务器的所有玩家一起生效。

## 安装

1. 构建产物目录（或直接把源码构建后的输出）整体放到：

   ```text
   <SPT根目录>\SPT_Runtime\user\mods\NoInsureFilter\
   ```

   目录里需要：`NoInsureFilter.dll`、`config.json`、`insure-targets.json`；`package.json` 可一并放入（人类可读元数据，SPT 4.1.6 并不读取它）。

2. 重启 SPT 服务端。**必须重启服务端**，模组只在服务端启动时执行。

3. 客户端重新登录一次（重建模板缓存），投保界面即生效。

> 只有一个 dll 会被加载：SPT 会把 mod 目录下所有 dll 当 mod 加载，别把依赖 dll 丢进去。

## 使用

### 生效时机

- 服务端启动时跑一次补丁 + 清保单（`OnLoad`）
- 之后前若干次更新里再复查几遍（`IOnUpdate`），防止别的 mod 在 `PostLoad` 之后才注入物品
- 客户端需要重新登录才会拿到新模板；服务端重启即可恢复原样（改动全在内存）

### 配置文件 `config.json`

| 字段 | 默认 | 作用 |
| --- | --- | --- |
| `enabled` | `true` | 总开关，`false` 时模组完全不动作 |
| `dryRun` | `false` | 演练模式：只统计、不改模板、不清保单，用来先看会命中多少 |
| `disableKeys` | `true` | 所有钥匙不可投保 |
| `disableContainers` | `true` | 所有带储物格的容器不可投保 |
| `disableExplicitTpls` | `true` | `insure-targets.json` 的显式清单不可投保 |
| `clearExistingPolicies` | `true` | 启动时清空档案里已有保单 |
| `writeReport` | `true` | 是否写 `report.json` |
| `reportFile` | `"report.json"` | 报告文件名 |
| `auditTpls` | eTG-c、Propital | 审计物品：把它们的属性快照写进报告，方便对比"被改了没有" |
| `suspectNameHints` | `key`/`钥匙`/`ключ` | 报告里"名字像钥匙、但没命中钥匙节点"的可疑清单关键字 |

> `config.json` 里没有出现的键按代码默认值处理（例如文件里本来没有 `dryRun`，想要演练就手动加一行 `"dryRun": true`）。

最省事的安全起见：不确定时先把 `dryRun` 设为 `true` 跑一次，看 `report.json` 的命中数，再改成 `false`。

### 启动日志怎么读

服务端控制台会打印一行统计，类似：

```text
scanned=... keys=... containers=... explicit=... newlyPatched=... disabledTotal=...
cleared insurance ... pendingPolicies=... inRaidMarks=...
```

- `disabledTotal` 是本次运行后处于不可投保状态的模板总数
- `cleared insurance` 那行是清保单的结果（清了几个档案、多少条保单）

### `report.json`

每次启动覆盖写入一次：命中数量、可疑清单（`suspects`）、容器根（`containerRoots`）、审计物品属性快照。排查"某个东西怎么还能投保"时先看这里。

## 关闭 / 卸载

- 临时关闭：`config.json` 的 `enabled` 改成 `false`，重启服务端
- 完全卸载：删掉 `user\mods\NoInsureFilter\` 整个目录，重启服务端（模板恢复原版、已清掉的保单不会自动恢复）

## 从源码使用（不发 Tag / Release）

**本仓库不发布 Git Tag，也不提供任何 Release / 二进制包。** 想用就直接拿源码，自己构建：

```bash
git clone https://github.com/WS-CatGirl/SPT-NoInsureFilter.git
cd SPT-NoInsureFilter

# 默认在仓库同级目录找 SPT_Runtime；也可以显式指定
dotnet build -c Release -p:SptDir="D:\SPT\SPT_Runtime"
```

产物在 `bin\Release\`：`NoInsureFilter.dll` + `config.json` + `insure-targets.json`，整个目录放进 `SPT_Runtime\user\mods\` 即可。

需要 .NET 10 SDK（`TargetFramework=net10.0`）。

为什么不做 Release：这个模组的全部行为都由 `config.json` 和 `insure-targets.json` 决定，源码就是唯一的"发布物"；直接构建能保证与你当前的 SPT 版本对齐，也不会有二进制和源码版本对不上的问题。

## 工作原理（简要）

- 入口：`[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]` + `IOnLoad.OnLoadAsync`，在所有 mod 注入完之后执行
- 模板表：注入 `TemplateTable`，`Items` 是 `Dictionary<MongoId, TemplateItem>`；`/client/items` 每次请求实时序列化内存表，所以改内存不需要重建缓存
- 钥匙判定：沿 `TemplateItem.Parent` 祖先链上溯，命中钥匙节点（Key / KeyMechanical / Keycard）即算钥匙
- 容器判定：`Properties.Grids` 里任一格 `cellsH * cellsV > 0` 即算容器
- 兜底：`insure-targets.json` 的 `explicitTpls` 覆盖"内容物不是任何容器直接子项"的情况
- 清保单：`InsuranceService.ResetInsurance(sessionId)` + `profile.InsuranceList.Clear()` + `SaveServer.SaveProfileAsync`

细节见 `docs/insure-research.md`（SPT 4.1.6 服务端 mod 契约与投保判定机制的实测记录）。

## 兼容性

- SPT 4.1.x（开发与验证版本 4.1.6，游戏 0.16.9.5）
- 若客户端另装了对 `InsuranceDisabled` 做二次改写的插件，可能出现"界面显示被改回去"的情况；服务端判定仍以服务端为准
- 与"保单恢复""保险费用"类 mod 的叠加效果未逐一验证，冲突时优先看各自日志

## 许可证

MIT，见 `LICENSE`。

## 开源信息

- 仓库里没有任何密钥、`.env`、日志或构建产物；`bin/`、`obj/`、`report.json` 由 `.gitignore` 过滤
- `insure-targets.json` 由 `tools/make_targets.py` 生成，可按 SPT 版本重跑
- 提交签名：提交信息使用 GPG 签名（`Good signature`），可用 `git log --show-signature` 校验
