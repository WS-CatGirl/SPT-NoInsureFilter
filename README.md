# No Insure Filter（服务端 mod，SPT 4.1.6）

[English](README.en.md) | **简体中文**

一个**纯服务端**的 SPT 模组：把「钥匙」和「容器」设置为**不可投保**，让玩家死了就是死了，装备回不来。

> ⚠️ **设计目的：这是一个「提高难度」的模组，不是修复 bug。**
> 它**故意**让钥匙、安全箱、文件包、物品箱、武器箱、THICC 包等容器无法投保——死亡即失去，逼玩家承担风险、谨慎撤离、认真规划携带物。如果你更想要宽松体验，请到 `config.json` 里把对应开关关掉，而不要把它当成故障来排查。

---

## 这个模组做什么

启动时改写物品模板内存表中的 `InsuranceDisabled` 字段，使以下物品在客户端投保界面**不可选、不可投保**：

| 类别 | 是否禁保 | 说明 |
| --- | --- | --- |
| 所有**钥匙** | ✅ 禁 | 含 mod 添加的「克隆 + `parentId` 指向钥匙节点」的钥匙，按祖先链判定，不依赖名字 |
| 所有**容器**（有储物格） | ✅ 禁 | 安全箱（SICC / Kappa / WZ）、文件包（Docbag）、物品箱、武器箱、药品箱、弹药箱、钱箱、手枪箱、THICC 包等 |
| `insure-targets.json` 的**显式清单** | ✅ 禁 | 容器内容物的模板兜底，覆盖「内容物不是任何容器直接子项」的情况 |
| **背包** | ❌ 不禁 | 提高难度但不至于恶心人：背包仍可投保 |
| **弹挂 / 弹挂甲** | ❌ 不禁 | 两者同属一个基类，一并放开 |
| **口袋（Pockets）** | ❌ 不禁 | 角色自带容器，放开 |
| 普通装备 / 弹药 / 药品 / 武器 | ❌ 不禁 | 不碰 |

另外：档案里**已有的保单会被清空**（`InsuranceList` 落盘清空 + 内存保单重置），避免旧保单继续生效。

只改 `InsuranceDisabled` 一个字段，**不写** `items.json`，不碰其它属性；所有改动都在服务端内存里，重启服务端即恢复原样。

## 服务端必需，客户端可选装 F12 开关插件

| 证据 | 说明 |
| --- | --- |
| 目标框架 `net10.0` | SPT 服务端插件框架（客户端是 Unity/IL2CPP，不走 .NET 10） |
| 只引用 `SPTarkov.Server.Core` / `SPTarkov.DI` / `SPTarkov.Common` | 全是服务端程序集 |

服务端在 `PostLoad` 阶段把模板表内存改好，客户端登录时通过 `/client/items` 拉到的就是这份数据，投保界面读的是同一个字段。同一服务器的所有玩家一起生效。

**客户端不装也能用**：原版 SPT 客户端即可。如果你想要「游戏内 F12 一键开关」，可以额外装一个可选小插件（`client/` 目录，见下文），它只负责读写服务端的 `enabled` 字段，不参与任何游戏逻辑。

## 安装

1. 把构建产物（或源码构建输出）整体放到：

   ```text
   <SPT根目录>\SPT_Runtime\user\mods\NoInsureFilter\
   ```

   目录里至少需要：`NoInsureFilter.dll`、`config.json`、`insure-targets.json`。`package.json` 可一并放入（人类可读元数据，SPT 4.1.6 不读取它）。

2. 重启 SPT 服务端。**必须重启服务端**——模组只在服务端启动时执行。

3. 客户端重新登录一次（重建模板缓存），投保界面即生效。

4. （可选）想在游戏里用 F12 开关：把 `client/NoInsureFilter.Client` 的构建产物 `NoInsureFilter.Client.dll` 放到

   ```text
   <SPT根目录>\BepInEx\plugins\NoInsureFilter\
   ```

   重启游戏后按 F12，即可在 BepInEx ConfigurationManager 里看到 **NoInsureFilter Client**。
   （F12 里的开关改完后，同样要**重启 SPT 服务端**才生效，见「游戏内开关」一节。）

> 只有 `NoInsureFilter.dll` 会被加载：SPT 会把 mod 目录下**所有** dll 当 mod 加载，别把依赖 dll 丢进去。

## 使用

### 生效时机

- 服务端启动时跑一次补丁 + 清保单（`OnLoad`，`OnLoadOrder.PostLoad`，即所有 mod 注入完之后）
- 之后前若干次更新里再复查几遍（`IOnUpdate`），防止别的 mod 在 `PostLoad` 之后才注入物品
- 客户端需要重新登录才会拿到新模板；服务端重启即可完全恢复

### 配置文件 `config.json`

| 字段 | 默认 | 作用 |
| --- | --- | --- |
| `enabled` | `true` | 总开关，`false` 时模组完全不动作（手改或 F12 改完都要**重启服务端**） |
| `dryRun` | `false` | 演练模式：只统计、不改模板、不清保单，用来先看会命中多少 |
| `disableKeys` | `true` | 所有钥匙不可投保 |
| `disableContainers` | `true` | 所有带储物格的容器不可投保（**不含**下面排除的装备） |
| `disableExplicitTpls` | `true` | `insure-targets.json` 的显式清单不可投保 |
| `clearExistingPolicies` | `true` | 启动时清空档案里已有保单 |
| `writeReport` | `true` | 是否写 `report.json` |
| `reportFile` | `"report.json"` | 报告文件名 |
| `auditTpls` | eTG-c、Propital | 审计物品：把它们的属性快照写进报告，方便对比「被改了没有」 |
| `suspectNameHints` | `key` / `钥匙` / `ключ` | 报告里「名字像钥匙、但没命中钥匙节点」的可疑清单关键字 |
| `excludedContainerBases` | 背包 / 弹挂·弹挂甲 / 口袋 三个基类 id | **不禁保**的容器基类：命中这些祖先链的容器一律跳过（背包 `5448e53e…`、弹挂与弹挂甲同属 `5448e528…`、口袋 `557596e6…`） |

> `config.json` 里没出现的键按代码默认值处理（例如文件里本来没有 `dryRun`，想要演练就手动加一行 `"dryRun": true`）。
> 想连背包/弹挂也一起禁保？把 `excludedContainerBases` 设成 `[]` 即可。

最省事的安全起见：不确定时先把 `dryRun` 设为 `true` 跑一次，看 `report.json` 的命中数，再改成 `false`。

### 游戏内开关（F12，可选）

> ⚠️ **这个开关不会立刻生效。** 模组只在 SPT 服务端**启动时**读取一次 `enabled`，
> 在 F12 里改完必须：**完整重启 SPT 服务端 → 客户端重新登录一次**，才能看到变化。
> F12 只是把值写进文件，**不会**改变运行中的任何游戏数据。

装了客户端插件后：游戏内按 `F12` → **NoInsureFilter Client** → 「常规 Setting」→「启用禁保模块（改动需重启服务端才生效）」，默认开。

- 开关改的是服务端文件 `SPT_Runtime\user\mods\NoInsureFilter\config.json` 里的 `enabled` 字段；
- 生效时机是**下一次服务端启动**，不是当前这一局；
- 插件启动时会读一次 `config.json` 的当前值，所以 F12 里显示的开关状态和服务端保持一致；
- 没装插件也不影响：直接手改 `config.json` 的 `enabled`，效果完全相同。

### 启动日志怎么读

服务端控制台会打印一行统计：

```text
[NoInsureFilter] pass 'OnLoad': scanned=5655 keys=279 containers=287 excludedGear=161 explicit=498 newlyPatched=498 disabledTotal=868
[NoInsureFilter] cleared insurance for profile <id>: pendingPolicies=0 inRaidMarks=N
```

| 字段 | 含义 |
| --- | --- |
| `scanned` | 扫过的物品模板总数 |
| `keys` | 判定为钥匙的模板数 |
| `containers` | 被禁保的容器模板数 |
| `excludedGear` | 因为命中 `excludedContainerBases` 而**跳过**的容器数（背包/弹挂/弹挂甲/口袋） |
| `explicit` | 显式清单命中数 |
| `newlyPatched` | 本轮新改写为不可投保的数量 |
| `disabledTotal` | 全部运行完后处于不可投保状态的模板总数 |
| `cleared insurance` | 清保单结果（清了哪个档案、多少条保单、多少条在途标记） |

### `report.json`

每次启动覆盖写入一次：命中数量（含 `excludedContainerGear`）、可疑清单（`suspects`）、容器根（`containerRoots`）、审计物品属性快照。排查「某个东西怎么还能投保」时先看这里。

## 关闭 / 卸载

- 临时关闭：`config.json` 的 `enabled` 改成 `false`，重启服务端
- 只放开容器、保留钥匙：`disableContainers` 改 `false`
- 完全卸载：删掉 `user\mods\NoInsureFilter\` 整个目录，重启服务端（模板恢复原版；**已清掉的保单不会自动恢复**）
- 卸载 F12 开关插件：删掉 `BepInEx\plugins\NoInsureFilter\` 整个目录即可，不影响模组本体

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

客户端 F12 开关插件（可选）单独构建：

```bash
dotnet build client/NoInsureFilter.Client/NoInsureFilter.Client.csproj -c Release -p:GameDir="D:\SPT"
```

产物 `NoInsureFilter.Client.dll` 放进 `BepInEx\plugins\NoInsureFilter\`。需要 .NET SDK 8+（`netstandard2.1`，与游戏自带的 Unity 2022 managed 程序集对齐），编译时引用 `BepInEx\core\BepInEx.dll` 和 `EscapeFromTarkov_Data\Managed\UnityEngine*.dll`；`GameDir` 默认按「仓库放在 SPT 根目录下」推断，路径不同就显式传。

为什么不做 Release：这个模组的全部行为都由 `config.json` 和 `insure-targets.json` 决定，源码就是唯一的「发布物」；直接构建能保证与你当前的 SPT 版本对齐，也不会有二进制和源码版本对不上的问题。

## 工作原理（简要）

- 入口：`[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]` + `IOnLoad.OnLoadAsync`，在所有 mod 注入完之后执行
- 模板表：注入 `TemplateTable`，`Items` 是 `Dictionary<MongoId, TemplateItem>`；`/client/items` 每次请求实时序列化内存表，所以改内存不需要重建缓存
- 钥匙判定：沿 `TemplateItem.Parent` 祖先链上溯，命中钥匙节点（Key / KeyMechanical / Keycard）即算钥匙，与本地化名字无关
- 容器判定：`Properties.Grids` 里任一格 `cellsH * cellsV > 0` 即算容器
- 容器排除：若该模板的祖先链命中 `excludedContainerBases`（背包 / 弹挂·弹挂甲 / 口袋），整条判定链跳过——`containers` 与 `explicit` 都不再命中它
- 兜底：`insure-targets.json` 的 `explicitTpls` 覆盖「内容物不是任何容器直接子项」的情况
- 清保单：`InsuranceService.ResetInsurance(sessionId)` + `profile.InsuranceList.Clear()` + `SaveServer.SaveProfileAsync`

细节见 `docs/insure-research.md`（SPT 4.1.6 服务端 mod 契约与投保判定机制的实测记录）。

## 兼容性

- SPT 4.1.x（开发与验证版本 4.1.6，游戏 0.16.9.5）
- 若客户端另装了对 `InsuranceDisabled` 做二次改写的插件，可能出现「界面显示被改回去」的情况；服务端判定仍以服务端为准
- 与「保单恢复」「保险费用」类 mod 的叠加效果未逐一验证，冲突时优先看各自日志

## 常见问题

**Q：为什么我的安全箱不能投保了？**
A：这是设计如此——容器全部禁保，包括安全箱。想放开就关 `disableContainers`。

**Q：为什么背包/弹挂还能投保？**
A：它们属于「不该恶心人」的装备，默认在 `excludedContainerBases` 里被排除。想一起禁掉就把该数组清空。

**Q：改了配置没反应？**
A：改 `config.json` 后必须**重启服务端**；客户端若已登录，还需要重新登录一次才会重新拉 `/client/items`。

**Q：F12 里打开了开关，游戏里没变化？**
A：F12 只是把 `config.json` 的 `enabled` 写进文件，模组要等**服务端下次启动**才读它。重启 SPT 服务端 + 客户端重登一次即可。

**Q：会不会影响我原来的 `items.json`？**
A：不会。全部改动在服务端内存，`items.json` 文件不会被写。删掉模组重启即恢复。

## 许可证

MIT，见 `LICENSE`。

## 开源信息

- 仓库里没有任何密钥、`.env`、日志或构建产物；`bin/`、`obj/`、`report.json` 由 `.gitignore` 过滤
- `insure-targets.json` 由 `tools/make_targets.py` 生成，可按 SPT 版本重跑
- `client/` 是可选客户端开关插件的源码（只读写 `enabled` 字段，不含任何游戏逻辑）
- 提交签名：提交信息使用 GPG 签名（`Good signature`），可用 `git log --show-signature` 校验
