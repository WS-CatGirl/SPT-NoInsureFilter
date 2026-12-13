# SPT 4.1.6 服务端 Mod 接口契约研究报告

> 目标：摸清「可编译 + 可被服务端加载」的 C# 服务端 mod 契约，并给出一个 `dotnet build` 通过的骨架工程。
> 所有结论都标注了验证方式：**【反射】**= 用 Mono.Cecil 直接读 `SPTarkov.Server.Core.dll`（4.1.6.0）元数据/IL；**【XML】**=`SPTarkov.Server.Core.xml` 文档；**【实测】**= 真跑 `dotnet build` / 真加载执行。
> 全程未修改 `SPT_Runtime` 下任何文件，未启停服务端，未启动游戏。

---

## 0. 结论速览

| 问题 | 结论 |
| --- | --- |
| 入口接口 | `SPTarkov.Server.Core.DI.IOnLoad`，唯一成员 `Task OnLoadAsync(CancellationToken)` |
| 注册方式 | 类型加 `[SPTarkov.DI.Annotations.Injectable(InjectionType.Singleton, ...)]`，由 DI 扫描自动注册 |
| 依赖注入 | 构造函数注入（`TemplateTable`、`ISptLogger<T>` 等），无需自建容器 |
| mod 元数据 | `SPTarkov.Server.Core.Models.Spt.Mod.IModMetadata`，**值必须硬编码在 C# 里**（`{ get; init; }`） |
| `package.json` | **服务端完全不解析**（全文搜索无读取代码），只是给人/管理器看的 |
| 物品表 | 注入 `SPTarkov.Server.Core.Models.Spt.Tables.TemplateTable` → `.Items` 是 `Dictionary<MongoId, TemplateItem>` |
| 改投保开关 | `item.Properties.InsuranceDisabled`（`bool?`），内存改写即可，**无需重建缓存**（`/client/items` 每次实时序列化内存表） |
| 服务端是否有投保判定 API | **没有**。`get_InsuranceDisabled` 全程序集只有 1 个调用者：记录类型的自动生成 `PrintMembers`（即只在打印/序列化时读），业务代码从不读 |
| 保单存储 | 内存 `InsuranceService.Insured`（sessionId→traderId→Item 列表）；档案 JSON 顶层 `insurance` ↔ `SptProfile.InsuranceList` |
| 落盘时机 | `SaveServer.SaveProfileAsync` → `user/profiles/<sessionId>.json`；档案只在加载时经 `InsuranceSaveLoadRouter` 反向同步 |
| 编译 | `net10.0` + 5 个 dll 引用（`Private=false`），`dotnet build` 0 警告 0 错误 |

---

## 1. mod 入口契约（最重要）

### 1.1 完整类型名

```text
接口：SPTarkov.Server.Core.DI.IOnLoad
成员：System.Threading.Tasks.Task OnLoadAsync(System.Threading.CancellationToken cancellationToken)
```

【反射】`IOnLoad` 在 `SPTarkov.Server.Core` 程序集中，只有这一个成员（XML 文档里那条 `M:SPTarkov.Server.Core.DI.IOnLoad.OnLoadAsync(System.Threading.CancellationToken)` 就是它）。

**不存在** `IMod` 接口要求；也不需要 `IDisposable`。`SPTarkov.Server.Core.DI` 下的生命周期接口全集（【反射】逐类型确认，**没有** `IOnUnload`、**没有** `IDeclareLoadSteps`）：

| 接口 | 成员 | 是否必需 |
| --- | --- | --- |
| `IOnLoad` | `Task OnLoadAsync(CancellationToken)` | **mod 入口必需** |
| `IOnDIConstruct` | `static Task OnDIConstructAsync(IServiceCollection, CancellationToken)` | 可选（容器构建前） |
| `IOnUpdate` | `Task<bool> OnUpdateAsync(long secondsSinceLastRun, CancellationToken)` | 可选（定时 tick） |
| `IOnBeforeEventRequestData` | （标记接口，无成员） | 可选（路由前置钩子） |
| `IOnAfterEventRequestData` | （标记接口，无成员） | 可选（路由后置钩子） |
| `ISerializer` | — | 内部使用 |

### 1.2 注册：`[Injectable]`

```text
特性：SPTarkov.DI.Annotations.Injectable  (System.Attribute, AttributeUsage = Class)
ctor：public void .ctor(InjectionType injectionType = Transient, int typePriority = 2147483647)

枚举：SPTarkov.DI.Annotations.InjectionType
    HostedService = 0
    Singleton     = 1
    Transient     = 2
    Scoped        = 3
```

⚠️ **`[Injectable]` 不带参数 = Transient**。mod 入口必须写 `[Injectable(InjectionType.Singleton, ...)]`，否则每次解析都会新建实例。

`typePriority` 可以传 `OnLoadOrder` 的常量（也是 int），骨架里用的是 `OnLoadOrder.PostLoad`（= 1000000）。

### 1.3 最小可加载形态（实测通过）

```csharp
using SPTarkov.Common.Models.Logging;
using SPTarkov.DI.Annotations;
using SPTarkov.Server.Core.DI;
using SPTarkov.Server.Core.Models.Spt.Tables;

namespace NoInsureFilter;

[Injectable(InjectionType.Singleton, OnLoadOrder.PostLoad)]
public class NoInsureFilterMod : IOnLoad
{
    private readonly TemplateTable _templateTable;
    private readonly ISptLogger<NoInsureFilterMod> _logger;

    public NoInsureFilterMod(TemplateTable templateTable, ISptLogger<NoInsureFilterMod> logger)
    {
        _templateTable = templateTable;
        _logger = logger;
    }

    public Task OnLoadAsync(CancellationToken cancellationToken)
    {
        _logger.Info("[NoInsureFilter] OnLoadAsync fired", null);
        return Task.CompletedTask;
    }
}
```

### 1.4 日志 API 细节（容易踩坑）

```text
类型：SPTarkov.Common.Models.Logging.ISptLogger`1   (程序集 SPTarkov.Common.dll)
  void Success(string data, Exception ex)
  void Error(string data, Exception ex)
  void Warning(string data, Exception ex)
  void Info(string data, Exception ex)
  void Debug(string data, Exception ex)
  void Critical(string data, Exception ex)
  void LogWithColor(string data, Color? textColor, Color? backgroundColor, Exception ex)
  void Log(LogLevel level, string data, Color? textColor, Color? backgroundColor, Exception ex)
  bool IsLogEnabled(LogLevel level)
```

⚠️ `ex` **没有默认值**，必须显式传 `null`：`_logger.Info("msg", null)`。
⚠️ `ISptLogger<ModType>` 是泛型闭合到你自己类型的，直接注入即可（DI 会构造）。

### 1.5 加载时序

服务端启动 → 加载数据库 → 反射扫描所有已加载程序集里带 `[Injectable]` 的类型 → 注册到容器 →
`SPTStartupHostedService` 解析所有 `IOnLoad` 实现并按 priority 排序 → 依次 `OnLoadAsync(ct)`。

实测证据：参照 `user\mods\AmmoWeightModifier\AmmoWeightModifier.dll` 与 `user\mods\ozen.InstantInsurance\ozen.InstantInsurance.dll`，两者结构完全一致（`<Xxx>Mod : IOnLoad` + `[Injectable]` + ctor 注入 + 一个 `ModMetadata : IModMetadata`）。

---

## 2. mod 元数据：`IModMetadata` 与 `package.json` 的真相

### 2.1 契约

```text
接口：SPTarkov.Server.Core.Models.Spt.Mod.IModMetadata
属性（全部是 { get; init; } —— 只有 init，没有 set）：
  string ModGuid
  string Name
  string Author
  List<string> Contributors
  SemanticVersioning.Version Version
  SemanticVersioning.Range SptVersion
  bool HasPrepatcher
  List<string> Incompatibilities
  Dictionary<string, SemanticVersioning.Range> ModDependencies
  string Url
  string License
```

写法（`init` 访问器 + 初始化器）：

```csharp
public class ModMetadata : IModMetadata
{
    public string ModGuid { get; init; } = "com.work.noinsurefilter";
    public string Name { get; init; } = "No Insure Filter";
    public string Author { get; init; } = "work";
    public List<string> Contributors { get; init; } = [];
    public SemanticVersioning.Version Version { get; init; } = SemanticVersioning.Version.Parse("0.1.0");
    public SemanticVersioning.Range SptVersion { get; init; } = new("~4.1.0");
    public bool HasPrepatcher { get; init; }
    public List<string> Incompatibilities { get; init; } = [];
    public Dictionary<string, SemanticVersioning.Range> ModDependencies { get; init; } = [];
    public string Url { get; init; } = "";
    public string License { get; init; } = "MIT";
}
```

注意：
- `Version` / `Range` 与 `System.Version` / `System.Range` **命名冲突（CS0104）**，必须写全名 `SemanticVersioning.Version` / `SemanticVersioning.Range`。
- `SemanticVersioning.Version` 没有公开 string 构造函数 → 用 `Version.Parse("0.1.0")`。
- `SemanticVersioning.Range` 有 `public Range(string rangeSpec, bool loose = false)` → `new("~4.1.0")`。

### 2.2 ★ `package.json` 不是加载必需

**【反射/实测】** 在 `SPT.Server.dll` + `SPTarkov.Server.Core.dll` 里对字面量 `"package.json"` 与所有字符串常量做全量搜索：**没有任何代码读取 package.json**（文件里出现的只有 `sptLogger.json`、`languages.json`、`LoadEnumPrepatch` 等）。

`SPTarkov.Server.Modding.ModLoader.LoadMod` 的真实行为：
```text
DirectoryInfo(dir).GetFiles()  → 只筛 "*.dll" (ldstr ".dll")
→ 每个 dll 记入 SptMod.Directory
→ 一个 dll 都没有时抛异常: "No Assemblies found in path: "
```

`ModLoader.LoadModMetadata` 的真实行为：
```text
GetModuleTypes(Module, path) → 取该程序集所有类型
→ Enumerable.SingleOrDefault<Type>(继承/实现 IModMetadata 的类型)
→ Activator.CreateInstance(type)
→ 校验 ModGuid / Name / Author / License 非空
   失败抛 ModLoaderException:
     "The mod metadata for: <path> is missing one of these properties: ModGuid, Name, Author, or License"
     "Duplicate mod metadata found for mod at path: <path>"
```

**推论（重要）**：
1. 每个 mod 程序集里必须有**恰好一个** `IModMetadata` 实现类型，且 `public`、**有无参构造函数**（`Activator.CreateInstance`）。
2. 那些"只有 package.json 里写元数据"的老 mod，在 4.1.6 下 `ModMetadata` 的 init 属性全是 null → 校验会失败。这就是为什么参照 mod 的 `ModMetadata.ModMetadata()` 构造函数体是空的、值却写在 C# 初始化器里。
3. mod 目录**必须有至少一个 .dll**，否则 `No Assemblies found in path:`。

保留 `package.json` 仍有价值：人可读、mod 管理器识别、方便记录版本。骨架工程仍会输出一份。

---

## 3. 物品模板表：拿到与内存改写

### 3.1 类型

```text
表类型：SPTarkov.Server.Core.Models.Spt.Tables.TemplateTable
  prop Dictionary<SPTarkov.Server.Core.Models.Common.MongoId,
                 SPTarkov.Server.Core.Models.Eft.Common.Tables.TemplateItem> Items { get; set; }

模板：SPTarkov.Server.Core.Models.Eft.Common.Tables.TemplateItem
  prop MongoId Id
  prop string Name
  prop string Parent
  prop TemplateItemProperties Properties

属性块：SPTarkov.Server.Core.Models.Eft.Common.Tables.TemplateItemProperties
  prop bool? InsuranceDisabled { get; set; }      // 目标字段
```

注入方式（构造函数参数，顺序随意）：

```csharp
public MyMod(TemplateTable templateTable, ItemHelper itemHelper, ISptLogger<MyMod> logger) { ... }
```

其它可用单例：`ItemHelper`（`SPTarkov.Server.Core.Helpers.Items.ItemHelper`）、`ServerLocalisationService`、`ProfileHelper`、`SaveServer`、`InsuranceService`、`InsuranceController` 等，都直接写进构造函数即可。

### 3.2 改写 + 是否要重建缓存？——不需要

**【反射】`DataCallbacks.GetTemplateItems`（`/client/items` 的处理函数）的 IL**：

```text
HttpResponseUtil.GetStreamedBody<Dictionary<MongoId, TemplateItem>>(templateTable.Items, 0, null)
```

→ 每个请求都**实时序列化内存里的 `templateTable.Items`**，中间没有任何缓存或快照。

所以：

```csharp
foreach (var (tpl, item) in _templateTable.Items)
    if (item?.Properties is not null)
        item.Properties.InsuranceDisabled = false;   // 或 true
```

在 `OnLoadAsync` 里改完即生效，**不需要**调用任何 rebuild/reload。
唯一的时序约束：必须在客户端发起 `/client/items`（进入游戏前的物品数据拉取）**之前**完成 —— `OnLoadAsync` 天然早于任何 HTTP 请求。
注意客户端会缓存这份数据，改完要**重启游戏客户端**才看得到，服务端重启不需要额外动作。

### 3.3 现网数据分布（实测统计 `items.json`）

| 值 | 数量 |
| --- | --- |
| `"InsuranceDisabled": true` | **279** |
| `"InsuranceDisabled": false` | 4 298 |
| 未声明（null） | 其余 |

文件：`D:\SPT\SPT_Runtime\SPT_Data\database\templates\items.json`（19,565,449 字符，顶层 `{ tplid: template }`）。
→ 默认只有 279 个模板明确禁止投保，其余都可保。做"全部可保"只需把 `true`→`false`。

---

## 4. 保险相关 API 可用性

### 4.1 关键结论：**服务端没有"某物品能否投保"的判定逻辑**

【反射】对 `InsuranceDisabled` 做**全程序集 IL 交叉引用扫描**（工具子命令 `il <regex>`，遍历所有方法的操作数）：

```text
TemplateItemProperties::get_InsuranceDisabled   ← 只被下面这一个调用
    .../TemplateItemProperties::PrintMembers      call get_InsuranceDisabled
TemplateItemProperties::set_InsuranceDisabled
TemplateItemProperties::get_InsuranceDisabled   field <InsuranceDisabled>k__BackingField
TemplateItemProperties::GetHashCode            field <InsuranceDisabled>k__BackingField
TemplateItemProperties::Equals                 field <InsuranceDisabled>k__BackingField
TemplateItemProperties::.ctor                  field <InsuranceDisabled>k__BackingField
InsuranceController::SendMail                  call IsMapLabsAndInsuranceDisabled
InsuranceController::SendMail                  call IsMapLabyrinthAndInsuranceDisabled
```

`get_InsuranceDisabled` 的**唯一调用者**是 `PrintMembers` —— C# `record` 编译器自动生成的打印方法。其余命中都是 backing field 的构造/相等性/哈希访问。Map 级的两个 `IsMap*AndInsuranceDisabled` 是**地图**维度（Labs / Labyrinth），与物品无关。

`InsuranceController.Insure(PmcData, InsureRequestData, MongoId)` 的 IL 里同样没有 `InsuranceDisabled` 检查。

**战术结论**：想改变"能不能投保"，服务端唯一有效的做法是**改变下发给客户端的模板数据**（即 §3 的内存改写）。服务端没有"拒绝投保请求"的钩子可直接调用；若要做服务端硬拦截，只能覆盖/替换 `InsuranceController` 的路由（风险高，不推荐）。

### 4.2 可用类型清单（全部【反射】确认）

```text
SPTarkov.Server.Core.Controllers.InsuranceController
  .ctor(ISptLogger<InsuranceController>, LocationTable, TradersTable, RandomUtil, TimeUtil,
        EventOutputHolder, ItemHelper, ProfileHelper, WeightedRandomHelper, PaymentService,
        InsuranceService, MailSendService, RagfairPriceService, ServerLocalisationService,
        SaveServer, InsuranceConfig, ICloner)
  void ProcessReturn()                                        // 定时处理到期的保单返还
  void ProcessReturnByProfile(MongoId sessionId)
  ItemEventRouterResponse Insure(PmcData, InsureRequestData, MongoId sessionId)
  void InsureSoftInserts(Item itemWithSoftInserts, PmcData, InsureRequestData)
  GetInsuranceCostResponseData Cost(GetInsuranceCostRequestData, MongoId sessionId)   // 投保报价
  内部：bool IsMapLabsAndInsuranceDisabled(Insurance, string labsId = "laboratory")
  内部：bool IsMapLabyrinthAndInsuranceDisabled(Insurance, string labyrinthId = "labyrinth")

SPTarkov.Server.Core.Services.Commerce.InsuranceService
  .ctor(ISptLogger<InsuranceService>, GlobalTable, TradersTable, RandomUtil, ItemHelper,
        TimeUtil, SaveServer, TraderHelper, ServerLocalisationService, MailSendService, InsuranceConfig)
  protected readonly Dictionary<MongoId, Dictionary<MongoId, List<Item>>> Insured    // ← 保单内存主存
  bool InsuranceDictionaryExists(MongoId sessionId)
  Dictionary<MongoId, List<Item>> GetInsurance(MongoId sessionId)     // traderId → items
  void ResetInsurance(MongoId sessionId)
  void ResetInsuranceTraderArray(MongoId sessionId, MongoId traderId)
  void AddInsuranceItemToArray(MongoId sessionId, MongoId traderId, Item itemToAdd)
  void StartPostRaidInsuranceLostProcess(PmcData pmcData, MongoId sessionID, string mapId)
  void StoreGearLostInRaidToSendLater(MongoId sessionId, List<InsuranceEquipmentPkg> equipmentPkg)
  List<InsuranceEquipmentPkg> MapInsuredItemsToTrader(MongoId sessionId, IEnumerable<Item> lostInsuredItems, PmcData pmcProfile)
  double GetRoublePriceToInsureItemWithTrader(PmcData, Item inventoryItem, MongoId traderId)

SPTarkov.Server.Core.Models.Spt.Config.InsuranceConfig : BaseConfig
  Dictionary<MongoId, double> ReturnChancePercent      // 各商人返还概率
  double ReturnTimeOverrideSeconds
  double StorageTimeOverrideSeconds
  double RunIntervalSeconds
  double MinAttachmentRoublePriceToBeTaken
  double ChanceNoAttachmentsTakenPercent
  bool   SimulateItemsBeingTaken
  Dictionary<string, object> ExtensionData
  string Kind
```

**没有** `IsInsurable(item)` / `CanInsure(...)` 这类方法 —— 再次印证 4.1。

---

## 5. 保单数据在哪、何时落盘、怎么清空

### 5.1 两处存储

| 位置 | 字段 | 说明 |
| --- | --- | --- |
| 内存（运行时主存） | `InsuranceService.Insured`：`Dictionary<MongoId /*sessionId*/, Dictionary<MongoId /*traderId*/, List<Item>>>` | 战局结束后 `StartPostRaidInsuranceLostProcess` 往里写 |
| 档案 JSON | 顶层 `insurance` ↔ `SptProfile.InsuranceList`（`List<SPTarkov.Server.Core.Models.Eft.Profile.Insurance>`） | `Insurance { ScheduledTime, TraderId, MaxStorageTime, SystemData, MessageType, MessageTemplateId, Items }` |
| 档案 JSON（战局内） | `characters.pmc.InsuredItems` ↔ `PmcData.InsuredItems`（`BotBase.InsuredItems`，`List<InsuredItem>`，字段 `MongoId TId` / `MongoId? ItemId`） | 战局中"已投保物品"标记 |

### 5.2 同步方向（容易搞反）

【反射】`SPTarkov.Server.Core.Routers.SaveLoad.InsuranceSaveLoadRouter : SPTarkov.Server.Core.DI.SaveLoadRouter`：

```text
[Injectable(Transient, int.MaxValue)]
protected SptProfile HandleLoadInternal(SptProfile profile)   // 函数体只有 InsuranceList 的 get/set（判空修正）
protected List<HandledRoute> GetHandledRoutes()
```

而 `SaveLoadRouter.HandleLoad` 的**唯一调用方**是：

```text
SPTarkov.Server.Core.Servers.SaveServer/<LoadProfileAsync>d__21::MoveNext
```

→ 即：**读档时**才走 router（把档案里的 `insurance` 装回内存结构），落盘走 `SaveServer.SaveProfileAsync`。

`SaveProfileAsync` 的 IL 关键点：
```text
SemaphoreSlim 按 sessionId 串行化 → 计算 saveMd5 去重（内容没变就不写盘）
→ filePath = <profiles dir> + "user/profiles/" + sessionId + ".json"
→ 写盘  → 返回 long（id 或大小）
```

落盘触发点：战局结束、定期自动保存、服务端正常关闭。所以**直接改内存不同步到档案时，重启后会被档案里的旧值覆盖**。

### 5.3 清空"已有保单"的可行做法

按侵入性从低到高：

1. **只清内存**（下次重启失效）：`someInsuranceService.GetInsurance(sessionId)` 取到 traderId→items 字典后 `Clear()`，或 `ResetInsurance(sessionId)`。
   - ⚠️ `ResetInsurance` 需要 `MongoId sessionId`；sessionId 来自 `SaveServer.GetProfiles()` 的 key。
2. **内存 + 档案**（持久）：先清内存，再清 `SptProfile.InsuranceList`（`profile.InsuranceList.Clear()`），然后 `await saveServer.SaveProfileAsync(sessionId, ct)` 落盘。
3. **只清档案**（离线操作）：等服`insurance` 数组置空 —— 但**不推荐**，任务禁止改档案文件。

⚠️ 注意副作用：已经发出的"保险到期返还"邮件/对话不会被清（`MailSendService` 已投递的消息无法撤回），清保单只影响后续返还。

---

## 6. 编译配方（已实测 build 通过）

### 6.1 环境

- SDK：`C:\Program Files\dotnet\sdk\11.0.100-preview.7.26381.103`，`dotnet --version` = `11.0.100-preview.7.26381.103`
- 本机共享运行时：`Microsoft.NETCore.App 10.0.16`、`Microsoft.AspNetCore.App 10.0.16`
- 服务端：`SPT.Server.runtimeconfig.json` 里 `"tfm": "net10.0"`，请求 10.0.0
- **所以 `TargetFramework` 必须写 `net10.0`**（写 net9/net8 都能"编译过"，但引用 net10 的 SPT dll 会出 CG/CS 警告，且运行期 ALC 不保证匹配）

### 6.2 完整 csproj

```xml
<Project Sdk="Microsoft.NET.Sdk">

  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <LangVersion>latest</LangVersion>
    <Nullable>disable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <AssemblyName>NoInsureFilter</AssemblyName>
    <RootNamespace>NoInsureFilter</RootNamespace>

    <!-- SPT loads the mod dll into the server's own AssemblyLoadContext:
         never copy SPT assemblies next to the mod. -->
    <CopyLocalLockFileAssemblies>false</CopyLocalLockFileAssemblies>
    <GenerateDependencyFile>false</GenerateDependencyFile>
    <DebugType>portable</DebugType>
    <AppendTargetFrameworkToOutputPath>false</AppendTargetFrameworkToOutputPath>
    <ProduceReferenceAssembly>false</ProduceReferenceAssembly>
  </PropertyGroup>

  <!-- Path to the SPT server install. Override with -p:SptDir=... if it moves. -->
  <PropertyGroup>
    <SptDir Condition="'$(SptDir)' == ''">D:\SPT\SPT_Runtime</SptDir>
  </PropertyGroup>

  <ItemGroup>
    <Reference Include="SPTarkov.Server.Core">
      <HintPath>$(SptDir)\SPTarkov.Server.Core.dll</HintPath>
      <Private>false</Private>
    </Reference>
    <Reference Include="SPTarkov.DI">
      <HintPath>$(SptDir)\SPTarkov.DI.dll</HintPath>
      <Private>false</Private>
    </Reference>
    <Reference Include="SPTarkov.Common">
      <HintPath>$(SptDir)\SPTarkov.Common.dll</HintPath>
      <Private>false</Private>
    </Reference>
    <Reference Include="SemanticVersioning">
      <HintPath>$(SptDir)\SemanticVersioning.dll</HintPath>
      <Private>false</Private>
    </Reference>
    <Reference Include="Spectre.Console">
      <HintPath>$(SptDir)\Spectre.Console.dll</HintPath>
      <Private>false</Private>
    </Reference>
  </ItemGroup>

  <!-- Ship package.json with the dll (SPT mod folder layout). -->
  <ItemGroup>
    <None Update="package.json">
      <CopyToOutputDirectory>PreserveNewest</CopyToOutputDirectory>
    </None>
  </ItemGroup>

</Project>
```

关键点逐条：
- `Private=false`（= `CopyLocal=false`）：**绝对不要**把 `SPTarkov.Server.Core.dll` 等复制到 mod 目录，否则会与主程序的版本冲突（mod 加载进同一个 ALC）。
- `CopyLocalLockFileAssemblies=false` + `GenerateDependencyFile=false`：产物目录干净，只有 dll/pdb。
- **不要**加 `EnableDynamicLoading=true`：它会额外生成 `<Name>.runtimeconfig.json`，SPT 不需要。
- `AppendTargetFrameworkToOutputPath=false`：产物直接在 `bin\Release\`，方便拷到 mod 目录。
- 引用的 5 个 dll 里，**只有前 3 个是编译必需**（`SPTarkov.Server.Core` / `SPTarkov.DI` / `SPTarkov.Common`）；`SemanticVersioning` 是 `IModMetadata` 属性类型必需，`Spectre.Console` 是 `ISptLogger` 签名里 `Color` 类型所需（不引用会 CS0012）。

### 6.3 实测 build 结果

```
> dotnet build .\NoInsureFilter.csproj -c Release
Build succeeded.
    0 Warning(s)
    0 Error(s)
Time Elapsed 00:00:00.70
```

产物：`D:\SPT\work\api-scout\NoInsureFilter\bin\Release\`
```text
NoInsureFilter.dll      8 704 B
NoInsureFilter.pdb
package.json
```
（只有这 3 个文件，没有多余的 SPT dll 副本 —— 符合预期。）

**引用的 dll 列表（绝对路径）**：
```text
D:\SPT\SPT_Runtime\SPTarkov.Server.Core.dll
D:\SPT\SPT_Runtime\SPTarkov.DI.dll
D:\SPT\SPT_Runtime\SPTarkov.Common.dll
D:\SPT\SPT_Runtime\SemanticVersioning.dll
D:\SPT\SPT_Runtime\Spectre.Console.dll
```

### 6.4 产物自检（Cecil 读产出 dll）

```text
NoInsureFilter.NoInsureFilterMod  implements [SPTarkov.Server.Core.DI.IOnLoad]
  [attr] SPTarkov.DI.Annotations.Injectable(1, 1000000)     ← Singleton + PostLoad
  .ctor(TemplateTable, ISptLogger<NoInsureFilterMod>)
  Task OnLoadAsync(CancellationToken)
NoInsureFilter.ModMetadata        implements [SPTarkov.Server.Core.Models.Spt.Mod.IModMetadata]
```

### 6.5 输出到 mod 目录

`dotnet build` 的输出留在 `work` 目录内（任务要求）。要上车时手动拷：

```powershell
# 目标目录（示例，务必确认路径后再执行；本任务未执行此步）
# D:\SPT\SPT_Runtime\user\mods\NoInsureFilter\
#   NoInsureFilter.dll
#   package.json
```

若想自动化，在 csproj 里加一个可选 target（默认关闭，避免误写游戏目录）：

```xml
<Target Name="CopyToMods" AfterTargets="Build" Condition="'$(DeployMods)' == 'true'">
  <ItemGroup>
    <ModFiles Include="$(TargetDir)$(AssemblyName).dll;$(TargetDir)package.json" />
  </ItemGroup>
  <Copy SourceFiles="@(ModFiles)" DestinationFolder="$(SptDir)\user\mods\$(AssemblyName)\" />
</Target>
```

---

## 7. mod 包结构

参照 `D:\SPT\SPT_Runtime\user\mods\AmmoWeightModifier\`：

```text
user\mods\<ModFolderName>\
    <Mod>.dll            ← 必需，且必须至少有一个 .dll
    package.json         ← 服务端不读；给人/管理器看
    config\config.json   ← 可选，自定义配置
    README.md            ← 可选
```

`package.json` 参考字段（AmmoWeightModifier 的实际结构）：

```json
{
  "name": "No Insure Filter",
  "version": "0.1.0",
  "main": "NoInsureFilter.dll",
  "license": "MIT",
  "author": "work",
  "sptVersion": "~4.1.0",
  "incompatibilities": []
}
```

**最低要求只有一个 dll**。`package.json` 里的值不会覆盖 C# 里的 `ModMetadata`（后者才是权威）。

---

## 8. 骨架工程与运行验证

### 8.1 骨架内容

`D:\SPT\work\api-scout\NoInsureFilter\`
```text
NoInsureFilter.csproj
Mod.cs              ← IOnLoad 入口 + ModMetadata（只打日志 + 统计 InsuranceDisabled）
package.json
bin\Release\NoInsureFilter.dll  (+ .pdb, package.json)
```
`Mod.cs` 的实际逻辑：`OnLoadAsync` 里打印一行日志，遍历 `TemplateTable.Items` 统计 `InsuranceDisabled` 的 true/false/null 数量并打印，再挑第一个 `true` 的模板打印其 tpl/name。**不含任何业务逻辑**。

### 8.2 真加载验证（不启动服务端）

为了证明"可被服务端加载"而不触碰游戏，写了一个反射模拟器 `D:\SPT\work\api-scout\LoadProbe\`（net10.0 控制台）：

- 用 `AssemblyResolve` 探测 `SPT_Runtime` 与 `dotnet\shared\{Microsoft.NETCore.App,Microsoft.AspNetCore.App}\10.0.16`
- 复刻 `ModLoader` 行为：找 `IModMetadata` 单例类型 → `Activator.CreateInstance` → 校验四字段
- 用 `DispatchProxy` 造假 `ISptLogger<T>`（捕获日志文本）
- 手工构造 `TemplateTable`（反射 set `Items`：2 条假物品，一条 `InsuranceDisabled=true`）
- `Activator.CreateInstance(entry, table, logger)` → 调 `OnLoadAsync(CancellationToken.None)`

实测输出：

```text
IOnLoad: SPTarkov.Server.Core.DI.IOnLoad (from SPTarkov.Server.Core)
entry type: NoInsureFilter.NoInsureFilterMod public=True
Injectable: InjectionType=1 TypePriority=1000000
ctor: (SPTarkov.Server.Core.Models.Spt.Tables.TemplateTable, SPTarkov.Common.Models.Logging.ISptLogger`1[[NoInsureFilter.NoInsureFilterMod, NoInsureFilter, Version=1.0.0.0]])
metadata type: NoInsureFilter.ModMetadata, public ctor: True
  ModGuid    = com.work.noinsurefilter
  Name       = No Insure Filter
  Author     = work
  Version    = 0.1.0
  SptVersion = ~4.1.0
  License    = MIT
resolved ctor params: TemplateTable, ISptLogger`1
[Info] [NoInsureFilter] OnLoadAsync fired - mod loaded by the server
[Info] [NoInsureFilter] items=2 InsuranceDisabled=true:1 false:1 null:0
[Info] [NoInsureFilter] sample tpl=000000000000000000000001 name=Fake insured-disabled item InsuranceDisabled=True
RESULT: OK - OnLoadAsync executed
```

→ 入口类型、`[Injectable]` 语义、构造函数注入、metadata 校验、`OnLoadAsync` 实际执行，**五个环节全部实证通过**。

---

## 9. 未能确认 / 风险点

1. **`OnLoadOrder` 的具体常量值与语义**：只确认 `OnLoadOrder.PostLoad == 1000000` 可用（编译通过 + 特性参数解析为 1000000），其它名字（PreLoad 等）未逐一列举，也**没有验证**"priority 相同/不同的执行顺序"是否真的按升序。
2. **DI 容器对循环依赖的行为**：未测。若注入 `InsuranceController`、`SaveServer` 等重量级服务，理论上没问题，但未实跑验证。
3. **客户端判定的确切位置**：只证明了服务端不读 `InsuranceDisabled`，未能（也不需要）验证客户端哪段代码用它 —— 客户端是 obfuscated 的 Assembly-CSharp。
4. **`/client/items` 的客户端缓存时长**：结论"改完要重启客户端"来自 SPT 一般行为，本次未实测抓包确认。
5. **清空保单的 API 组合未实跑**：`ResetInsurance` / `InsuranceList.Clear()` + `SaveProfileAsync` 这条链是读 IL 得出的，没有真跑一次（因为不能启停服务端）。风险点：`SaveProfileAsync` 有 `saveMd5` 去重，若内容"看起来没变"可能跳过写盘；以及档案在被别处并发修改时可能被覆盖。
6. **`SemanticVersioning.Range` 的 `~4.1.0` 是否真被服务端接受**：metadata 校验只查四个非空字段，版本兼容性检查的严格程度未实测（启动时若有版本校验失败会在日志里报，属可观测风险）。
7. **`IOnDIConstruct` / `IOnUpdate` / `IOnBeforeEventRequestData` 的实际调用点与参数语义**：已从元数据确认它们存在且签名如上，但没追 `SPTStartupHostedService` 的 IL 验证"何时以何顺序调用"。
8. **`TemplateItemProperties` 是 `record`**：其 `Equals`/`GetHashCode` 会读 `InsuranceDisabled` 的 backing field。若服务端把模板对象用作字典键或放进 `HashSet` 去重，**原地改写会让哈希/相等性改变**，可能破坏集合不变量。本次未验证是否存在这种用法；保守做法是只在 `OnLoadAsync` 一次遍历中直接赋值（不要先塞进 HashSet 再改），本次骨架即如此。实际风险中低。

---

## 附录：本次使用的反射工具

`D:\SPT\work\api-scout\ReflectTool\`（net10.0 控制台 + Mono.Cecil）子命令：
```text
types <filter>              列出类型全名
member <typeFullName>       列成员签名
body <Type::Method>         反编译该方法 IL
il <regex>                  全库交叉引用：列出「用到匹配该 regex 的成员/类型」的所有方法的 IL 片段
find <symbol>               按名字搜类型/成员定义
strings <literal>           搜字符串常量
```
用于在不启动服务端的情况下查签名，所有本节结论都可由它复现。
