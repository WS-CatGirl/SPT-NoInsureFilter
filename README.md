# No Insure Filter（服务端 mod，SPT 4.1.6）

启动时改写物品模板表的 `InsuranceDisabled`，让**所有钥匙**、**所有带储物格的容器**以及**显式清单里的物品**在客户端投保界面上不可投保；同时清空档案里已有的保单。

## 工作原理

- 入口：`[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]` + `IOnLoad.OnLoadAsync`，在 `PostLoad`（最后一步）执行，此时所有 mod 已注入完自己的物品。
- 模板表：注入 `TemplateTable`，`Items` 是 `Dictionary<MongoId, TemplateItem>`；`/client/items` 每次请求都实时序列化这张内存表，所以内存改写不需要重建任何缓存。
- 钥匙判定：沿 `TemplateItem.Parent` 祖先链上溯，命中任一钥匙节点即算钥匙（`543be5e94bdc2df1348b4568` Key、`5c99f98d86f7745c314214b3` KeyMechanical、`5c164d2286f774194c5e69fa` Keycard）。mod 的钥匙都是"克隆 + parentId 指向钥匙节点"，所以一视同仁。
- 容器判定：`Properties.Grids` 里任一格 `cellsH * cellsV > 0` 即算容器（排除 0 面积的整理台之类的纯展示件）。
- 兜底：`insure-targets.json` 的 `explicitTpls`（容器内容 260 个模板 + 档案里查不到的 mod 物品），避免"内容物不是任何容器的直接子项"时漏掉。
- 保底复查：`IOnUpdateAsync` 在前 10 次更新里再跑几遍，回报新命中的数量，防止别的 mod 在 `PostLoad` 之后才注入物品。
- 清保单：`SaveServer.GetProfiles()` 遍历所有档案，`InsuranceService.ResetInsurance(sessionId)` 清内存、`profile.InsuranceList.Clear()` 清档案并用 `SaveServer.SaveProfileAsync` 落盘。

## 文件

| 文件 | 说明 |
| --- | --- |
| `NoInsureFilter.dll` | mod 本体（唯一会被加载的 dll，SPT 会把目录里所有 dll 都当 mod 加载） |
| `config.json` | 开关：`disableKeys` / `disableContainers` / `disableExplicitTpls` / `clearExistingPolicies` / `writeReport` |
| `insure-targets.json` | 钥匙节点 id、显式 tpl 清单（由 `tools/make_targets.py` + 安装脚本生成） |
| `report.json` | 每次启动覆盖写入：命中数量、可疑清单、审计物品（eTG-c / Propital）的属性快照 |
| `package.json` | 人类可读的 mod 元数据；**SPT 4.1.6 不读它**，真正的元数据硬编码在 dll 里的 `NoInsureFilterMetadata` |

## 只改 `InsuranceDisabled`

mod 不写 `items.json`，也不改任何其它字段；所有改动都在内存里，重启服务端即恢复原样（每次启动按当前配置重新打补丁）。

## 关闭 / 卸载

把 `config.json` 的 `enabled` 改成 `false` 后重启服务端即可全部失效；或直接删掉这个 mod 目录。

## 构建

```bash
# 默认在仓库同级目录找 SPT_Runtime；也可显式指定
dotnet build -c Release -p:SptDir="D:\SPT\SPT_Runtime"
```

产物在 `bin\Release\`：`NoInsureFilter.dll` + `config.json` + `insure-targets.json`，整个目录放进 `SPT_Runtime\user\mods\` 即可。

需要 .NET 10 SDK（`TargetFramework=net10.0`）。

## 开源信息

- 许可证：MIT（见 `LICENSE`）
- 仓库里**没有任何**密钥、`.env`、日志或构建产物；`bin/`、`obj/`、`report.json` 均由 `.gitignore` 过滤
- `insure-targets.json` 由 `tools/make_targets.py` 生成，可自行按版本重跑
- 技术调研：`docs/insure-research.md`（SPT 4.1.6 服务端 mod 契约与投保判定机制的实测记录）