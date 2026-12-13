using System;
using System.IO;
using System.Text;
using System.Text.RegularExpressions;
using BepInEx;
using BepInEx.Configuration;

namespace NoInsureFilter.Client
{
    /// <summary>
    /// 在游戏内 F12（BepInEx ConfigurationManager）里提供一个开关，
    /// 直接读写服务端模组的 config.json 的 enabled 字段。
    /// 注意：服务端只在启动时读取该字段，改完必须重启 SPT 服务端才生效。
    /// </summary>
    [BepInPlugin(PluginGuid, PluginName, PluginVersion)]
    public sealed class NoInsureFilterClient : BaseUnityPlugin
    {
        public const string PluginGuid = "com.wscatgirl.noinsurefilter.client";
        public const string PluginName = "NoInsureFilter Client";
        public const string PluginVersion = "0.1.0";

        private const string ServerConfigRelative = @"SPT_Runtime\user\mods\NoInsureFilter\config.json";

        private static readonly Regex EnabledPattern = new Regex(
            "\"enabled\"\\s*:\\s*(true|false)",
            RegexOptions.Compiled | RegexOptions.CultureInvariant);

        private readonly object _ioLock = new object();
        private ConfigEntry<bool> _enabled;
        private string _serverConfigPath;

        private void Awake()
        {
            try
            {
                _serverConfigPath = ResolveServerConfigPath();
                bool current = ReadEnabled(_serverConfigPath, true);

                _enabled = Config.Bind(
                    "常规 Setting",
                    "启用禁保模块（改动需重启服务端才生效）",
                    current,
                    "开 = 钥匙、容器、显式清单内的物品无法投保（保险界面不显示它们）。\n" +
                    "关 = 本模组完全不修改任何模板。\n" +
                    "\n" +
                    "【重要】在这里改完不会立刻生效！\n" +
                    "模组只在 SPT 服务端【启动时】读取一次 enabled 字段。\n" +
                    "正确流程：本开关 → 完整重启 SPT 服务端 → 客户端重新登录一次。\n" +
                    "F12 只是把值写进文件，本身不改变运行中的任何游戏数据。\n" +
                    "\n" +
                    "写入目标：SPT_Runtime\\user\\mods\\NoInsureFilter\\config.json");

                _enabled.SettingChanged += OnSettingChanged;

                // 以服务端 config.json 为权威：配置文件被手改过时，把 F12 里的值同步过来
                if (_enabled.Value != current)
                {
                    _enabled.Value = current;
                }

                Logger.LogInfo($"[NoInsureFilter] 客户端开关就绪：enabled={_enabled.Value}，目标文件 {_serverConfigPath}");
            }
            catch (Exception ex)
            {
                Logger.LogError("[NoInsureFilter] 初始化失败：" + ex);
            }
        }

        private void OnSettingChanged(object sender, EventArgs e)
        {
            try
            {
                bool value = _enabled.Value;
                WriteEnabled(_serverConfigPath, value);
                Logger.LogWarning($"[NoInsureFilter] 已写入 enabled={value}；重启 SPT 服务端后生效。");
            }
            catch (Exception ex)
            {
                Logger.LogError("[NoInsureFilter] 写入服务端 config.json 失败：" + ex);
            }
        }

        private static string ResolveServerConfigPath()
        {
            // BepInEx.Paths.BepInExRootPath 形如 <游戏根>\BepInEx
            string root = null;
            try
            {
                root = Paths.BepInExRootPath;
            }
            catch
            {
                // 忽略：退回到显式路径
            }

            if (!string.IsNullOrEmpty(root))
            {
                var parent = Directory.GetParent(root.TrimEnd('\\', '/'));
                if (parent != null)
                {
                    return Path.Combine(parent.FullName, ServerConfigRelative);
                }
            }

            return @"E:\Escape From Takov\" + ServerConfigRelative;
        }

        private static bool ReadEnabled(string path, bool fallback)
        {
            try
            {
                if (string.IsNullOrEmpty(path) || !File.Exists(path))
                {
                    return fallback;
                }

                string text = File.ReadAllText(path, Encoding.UTF8);
                Match m = EnabledPattern.Match(text);
                if (m.Success)
                {
                    return string.Equals(m.Groups[1].Value, "true", StringComparison.OrdinalIgnoreCase);
                }
            }
            catch
            {
                // 读取失败按默认值处理
            }

            return fallback;
        }

        private void WriteEnabled(string path, bool value)
        {
            lock (_ioLock)
            {
                if (string.IsNullOrEmpty(path))
                {
                    throw new InvalidOperationException("服务端 config.json 路径为空。");
                }
                if (!File.Exists(path))
                {
                    throw new FileNotFoundException("找不到服务端模组配置：", path);
                }

                string text = File.ReadAllText(path, Encoding.UTF8);
                Match m = EnabledPattern.Match(text);
                if (!m.Success)
                {
                    throw new InvalidDataException("config.json 中没有 enabled 字段。");
                }

                // 保留原文件的写法（冒号后是否有空格），只替换 true/false
                string prefix = m.Value.Substring(0, m.Value.Length - m.Groups[1].Length);
                string updated = text.Substring(0, m.Index) + prefix + (value ? "true" : "false")
                                 + text.Substring(m.Index + m.Length);
                string temp = path + ".tmp";
                File.WriteAllText(temp, updated, new UTF8Encoding(false));
                File.Copy(temp, path, true);
                File.Delete(temp);
            }
        }
    }
}
