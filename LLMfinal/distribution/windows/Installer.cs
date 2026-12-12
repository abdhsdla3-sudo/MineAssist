using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class Installer
{
    private const string Title = "MineAssist 간편 설치";
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    private static readonly string[] ProfileFiles = { "launcher_profiles.json", "launcher_profiles_microsoft_store.json" };
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };

    [STAThread]
    private static int Main()
    {
        Application.EnableVisualStyles();
        string minecraft = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), ".minecraft");
        string game = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MineAssist", "Minecraft");
        using (var mutex = new Mutex(false, @"Local\MineAssistWindowsSetup"))
        {
            try
            {
                try
                {
                    if (!mutex.WaitOne(0)) { throw new IOException("다른 MineAssist 설치 창을 닫은 뒤 다시 실행해 주세요."); }
                }
                catch (AbandonedMutexException) { }

                if (!ProfileFiles.Any(name => File.Exists(Path.Combine(minecraft, name))))
                {
                    if (MessageBox.Show("공식 Minecraft Launcher에서 로그인하고 Java Edition 화면을 한 번 열어 주세요. 런처를 닫은 다음 이 설치 파일을 다시 실행하면 됩니다.\n\n지금 런처를 열까요?", Title, MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                    {
                        OpenLauncher();
                    }
                    return 0;
                }

                if (MessageBox.Show("Minecraft Java Edition 1.21.10 전용입니다. Windows 10/11 64비트에서 사용하세요.\n\nMineAssist, Fabric Loader 0.17.3, Fabric API와 전용 Python을 설치합니다. Fabric이 없는 PC도 사용할 수 있습니다.\n\nMinecraft와 런처를 닫은 뒤 ‘예’를 누르세요.",
                    Title, MessageBoxButtons.YesNo, MessageBoxIcon.Information) != DialogResult.Yes) { return 0; }

                using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.Payload"))
                {
                    string profile = Install(minecraft, game, payload, CheckLauncherClosed);
                    var modelChoice = AskModel(SystemSpecs.TotalRamBytes(), SystemSpecs.LargestGpuMemoryBytes());
                    string selectedModel = ModelForChoice(modelChoice);
                    if (selectedModel != null)
                    {
                        string backend = Path.Combine(game, "mineassist", "backend", BackendInfo.Version);
                        string modelFile = selectedModel == SystemSpecs.Model4B ? SystemSpecs.BundledModelFile(AppDomain.CurrentDomain.BaseDirectory) : null;
                        var start = new ProcessStartInfo(Path.Combine(backend, "runtime", "python.exe"),
                            "-I -B -X utf8 \"" + Path.Combine(backend, "ai-setup.py") + "\" --game-directory \"" + game + "\"" + SystemSpecs.ModelArguments(selectedModel, modelFile))
                        { UseShellExecute = false, WorkingDirectory = backend };
                        using (var process = Process.Start(start))
                        {
                            process.WaitForExit();
                            if (process.ExitCode != 0)
                            {
                                MessageBox.Show("게임용 모드 설치는 완료됐지만 AI 설정은 완료되지 않았습니다. 설치 안내의 ‘AI 연결 설정.cmd’를 다시 실행하세요.", Title,
                                    MessageBoxButtons.OK, MessageBoxIcon.Information);
                            }
                        }
                    }
                    MessageBox.Show("Minecraft Java Edition 1.21.10용 설치가 완료되었습니다. 런처의 Java Edition 화면에서 ‘" + profile + "’을 선택하고 ‘플레이’를 누르세요.\n\n싱글플레이 월드에서 K를 눌러 MineAssist를 열 수 있습니다.\n\n전용 게임 폴더를 사용하므로 평소 쓰던 게임 설정과 월드는 기존 프로필에 있습니다.\n\n사용을 중단할 때는 전용 게임 폴더의 MineAssist-간편삭제.exe를 실행하세요.",
                        Title, MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
                OpenLauncher();
                return 0;
            }
            catch (Exception error)
            {
                MessageBox.Show(error.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
                return 1;
            }
        }
    }

    internal static DialogResult AskModel(long ram, long gpu)
    {
        bool prefer8B = SystemSpecs.Recommend(ram, gpu) == SystemSpecs.Model8B;
        return MessageBox.Show("AI 모델을 선택하세요.\n\n" + SystemSpecs.Describe(ram, gpu) + " → " + (prefer8B ? "8B" : "4B") + " 권장\n\n"
            + "예: Qwen3 8B · 답변 정확도 높음 · 약 5.2GB" + (prefer8B ? "  ← 권장" : "") + "\n"
            + "아니요: MineAssist 4B (Qwen3 4B 미세 조정) · 가벼움 · 약 2.5GB" + (prefer8B ? "" : "  ← 권장") + "\n"
            + "취소: AI 설치 생략 (기본 규칙·지식 답변만 사용)\n\n"
            + "그래픽 메모리 8GB 이상이면 8B, 그보다 작거나\n그래픽 카드가 없으면 4B를 권장합니다.\n\nOllama가 없으면 공식 앱도 내려받습니다. 인터넷과 약 15~20GB 여유 공간이 필요합니다. 실제 답변 생성 후 설정을 저장합니다.", Title,
            MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question, prefer8B ? MessageBoxDefaultButton.Button1 : MessageBoxDefaultButton.Button2);
    }

    internal static string ModelForChoice(DialogResult choice)
    {
        return choice == DialogResult.Yes ? SystemSpecs.Model8B : choice == DialogResult.No ? SystemSpecs.Model4B : null;
    }

    internal static string Install(string minecraft, string game, Stream payload, Action checkLauncherClosed)
    {
        checkLauncherClosed();
        var changes = new List<FileChange>();
        bool committed = false;
        try
        {
            using (var archive = new ZipArchive(payload, ZipArchiveMode.Read))
            {
                byte[] versionBytes = ReadEntry(archive.GetEntry("version.json"));
                var version = Json.Deserialize<Dictionary<string, object>>(Utf8.GetString(versionBytes));
                string versionId = (string)version["id"];
                string gameVersion = (string)version["inheritsFrom"];
                string profileId = "mineassist-" + gameVersion;
                string profileName = "MineAssist " + gameVersion;
                changes.Add(new FileChange(ChildPath(minecraft, "versions/" + versionId + "/" + versionId + ".json"), versionBytes));

                foreach (var entry in archive.Entries.Where(entry => entry.FullName.StartsWith("game/", StringComparison.Ordinal)))
                {
                    changes.Add(new FileChange(ChildPath(game, entry.FullName.Substring(5)), ReadEntry(entry)));
                }
                foreach (var entry in archive.Entries.Where(entry => entry.FullName.StartsWith("launcher/", StringComparison.Ordinal)))
                {
                    changes.Add(new FileChange(ChildPath(minecraft, entry.FullName.Substring(9)), ReadEntry(entry)));
                }

                int profileCount = 0;
                foreach (string file in ProfileFiles)
                {
                    string path = ChildPath(minecraft, file);
                    if (!File.Exists(path)) { continue; }
                    if (new FileInfo(path).Length > Json.MaxJsonLength) { throw new IOException("런처 프로필 파일이 너무 큽니다."); }
                    byte[] previous = File.ReadAllBytes(path);
                    var data = Json.Deserialize<Dictionary<string, object>>(Utf8.GetString(previous).TrimStart('\uFEFF'));
                    object profilesValue;
                    var profiles = data.TryGetValue("profiles", out profilesValue)
                        ? (Dictionary<string, object>)profilesValue : new Dictionary<string, object>();
                    object profileValue;
                    var profile = profiles.TryGetValue(profileId, out profileValue)
                        ? (Dictionary<string, object>)profileValue : new Dictionary<string, object>();
                    if (profile.Count == 0)
                    {
                        profile["created"] = DateTime.UtcNow.ToString("o");
                        profile["lastUsed"] = profile["created"];
                        profile["icon"] = "Crafting_Table";
                    }
                    profile["name"] = profileName;
                    profile["type"] = "custom";
                    profile["lastVersionId"] = versionId;
                    profile["gameDir"] = game;
                    profiles[profileId] = profile;
                    data["profiles"] = profiles;
                    changes.Add(new FileChange(path, Utf8.GetBytes(Json.Serialize(data)), previous));
                    profileCount++;
                }
                if (profileCount == 0) { throw new IOException("공식 런처의 Java Edition 화면을 한 번 연 뒤 닫아 주세요."); }

                // Only seed the dedicated profile's first-run language. Never replace
                // an existing options.txt (key bindings, graphics and language choices).
                string options = ChildPath(game, "options.txt");
                if (!File.Exists(options))
                {
                    changes.Add(new FileChange(options, Utf8.GetBytes("lang:ko_kr\n")));
                }

                foreach (var change in changes) { change.Stage(); }
                checkLauncherClosed();
                foreach (var change in changes) { change.Apply(); }
                committed = true;
                return profileName;
            }
        }
        catch (Exception installError)
        {
            bool rollbackFailed = false;
            foreach (var change in Enumerable.Reverse(changes))
            {
                try { change.RollBack(); }
                catch (IOException) { rollbackFailed = true; }
                catch (UnauthorizedAccessException) { rollbackFailed = true; }
            }
            string message = rollbackFailed ? "일부 파일을 복구하지 못했습니다. 남은 백업은 .mineassist-*.bak 파일입니다." : "원인을 확인하고 다시 실행해 주세요.";
            throw new IOException("설치를 완료하지 못했습니다. " + message + "\n\n" + installError.Message, installError);
        }
        finally
        {
            foreach (var change in changes) { change.Cleanup(committed); }
        }
    }

    private static byte[] ReadEntry(ZipArchiveEntry entry)
    {
        using (var input = entry.Open())
        using (var output = new MemoryStream())
        {
            input.CopyTo(output);
            return output.ToArray();
        }
    }

    internal static string ChildPath(string root, string name)
    {
        if (name.Split('/').Any(part => part.Length == 0 || part == "." || part == ".." || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0))
        {
            throw new IOException("설치 묶음에 잘못된 경로가 있습니다.");
        }
        string path = Path.Combine(root, name.Replace('/', Path.DirectorySeparatorChar));
        CheckPath(path);
        return path;
    }

    private static void CheckPath(string path)
    {
        for (string current = path; current != null; current = Path.GetDirectoryName(current))
        {
            try
            {
                if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                {
                    throw new IOException("설치 경로에서 링크를 발견했습니다: " + current);
                }
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
    }

    internal static void CheckLauncherClosed()
    {
        foreach (string name in new[] { "MinecraftLauncher", "Minecraft" })
        {
            var processes = Process.GetProcessesByName(name);
            foreach (var process in processes) { process.Dispose(); }
            if (processes.Length > 0) { throw new IOException("Minecraft Launcher를 완전히 종료한 뒤 다시 실행해 주세요."); }
        }
    }

    private static void OpenLauncher()
    {
        foreach (var folder in new[] { Environment.SpecialFolder.ProgramFilesX86, Environment.SpecialFolder.ProgramFiles })
        {
            string launcher = Path.Combine(Environment.GetFolderPath(folder), "Minecraft Launcher", "MinecraftLauncher.exe");
            if (File.Exists(launcher)) { Process.Start(launcher); return; }
        }
        Process.Start(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Windows), "explorer.exe"),
            @"shell:AppsFolder\Microsoft.4297127D64EC6_8wekyb3d8bbwe!Minecraft");
    }

    internal sealed class FileChange
    {
        private readonly string target;
        private readonly string staged;
        private readonly string backup;
        private readonly byte[] next;
        private readonly byte[] previous;
        private bool pending;
        private bool applied;
        private bool replaced;

        internal FileChange(string target, byte[] next, byte[] previous = null)
        {
            this.target = target;
            this.next = next;
            this.previous = previous;
            staged = target + ".mineassist-" + Guid.NewGuid().ToString("N");
            backup = staged + ".bak";
        }

        internal void Stage()
        {
            Directory.CreateDirectory(Path.GetDirectoryName(target));
            if (SameFile(next)) { return; }
            using (var output = new FileStream(staged, FileMode.CreateNew)) { output.Write(next, 0, next.Length); }
            pending = true;
        }

        internal void Apply()
        {
            if (!pending) { return; }
            CheckPath(target);
            if (previous != null && !SameFile(previous)) { throw new IOException("설치 중 런처 설정이 변경되었습니다. 런처를 닫아 주세요."); }
            replaced = File.Exists(target);
            if (replaced) { File.Replace(staged, target, backup); }
            else { File.Move(staged, target); }
            applied = true;
        }

        internal void RollBack()
        {
            if (!applied) { return; }
            if (replaced) { File.Replace(backup, target, null); }
            else { File.Delete(target); }
            applied = false;
        }

        internal void Cleanup(bool committed)
        {
            try
            {
                File.Delete(staged);
                if (committed && replaced) { File.Delete(backup); }
            }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }

        private bool SameFile(byte[] bytes)
        {
            return File.Exists(target) && new FileInfo(target).Length == bytes.Length && File.ReadAllBytes(target).SequenceEqual(bytes);
        }
    }
}

/// <summary>Recommends a local model from this PC's memory. Both models stay selectable.</summary>
internal static class SystemSpecs
{
    internal const string Model8B = "qwen3:8b-q4_K_M";
    // The light choice: Qwen3 4B fine-tuned for MineAssist (docs/knowledge/MODEL_SIZE_2026-12-06.md). Its GGUF ships
    // in the shared ZIP's 'AI 모델' folder (kept in step with distribution/ai-setup.json by test_distribution).
    internal const string Model4B = "mineassist-qwen3-4b:pick-v4-q4_K_M";
    internal const string Model4BFile = "MineAssist-Qwen3-4B-pick-v4-Q4_K_M.gguf";
    // Stock 4B: still accepted for configurations saved before the fine-tuned model.
    internal const string Model4BBase = "qwen3:4b-instruct-2507-q4_K_M";
    internal static readonly string[] Models = { Model4B, Model4BBase, Model8B };

    /// <summary>The 4B GGUF beside a helper started from the extracted shared ZIP ('간편 설치' or '수동 설치').</summary>
    internal static string BundledModelFile(string helperDirectory)
    {
        string path = Path.GetFullPath(Path.Combine(helperDirectory, "..", "AI 모델", Model4BFile));
        return File.Exists(path) ? path : null;
    }

    internal static string ModelArguments(string model, string modelFile)
    {
        if (!Models.Contains(model)) { throw new IOException("지원하지 않는 모델입니다."); }
        if (modelFile != null && (model != Model4B || modelFile.IndexOf('"') >= 0)) { throw new IOException("모델 파일 경로가 잘못되었습니다."); }
        return " --model " + model + (modelFile != null ? " --model-file \"" + modelFile + "\"" : "");
    }
    private const long GiB = 1024L * 1024 * 1024;
    // Measured with an 8,192-token context (docs/knowledge/MODEL_COMPARISON_2026-11-20.md): 8B used 6.3GB of
    // GPU memory and 4B 3.9GB at similar speed, and 8B answered clearly better. Cards sold as 8GB can report
    // slightly less, hence 7.5GiB.
    private const long GpuFor8B = 15 * GiB / 2;
    private const long RamFor8BWithoutGpuInfo = 16 * GiB;

    internal static string Recommend(long ramBytes, long gpuBytes)
    {
        if (gpuBytes > 0) { return gpuBytes >= GpuFor8B ? Model8B : Model4B; }
        // GPU memory unreadable: judge by system memory, since the model may then run largely on the CPU.
        return ramBytes >= RamFor8BWithoutGpuInfo ? Model8B : Model4B;
    }

    internal static string Describe(long ramBytes, long gpuBytes)
    {
        return "이 PC: RAM " + (ramBytes > 0 ? Gb(ramBytes) : "확인 불가") + ", 그래픽 메모리 " + (gpuBytes > 0 ? Gb(gpuBytes) : "확인 불가");
    }

    private static string Gb(long bytes)
    {
        return Math.Round(bytes / (double)GiB).ToString("0") + "GB";
    }

    internal static long TotalRamBytes()
    {
        var status = new MemoryStatusEx { Length = (uint)Marshal.SizeOf(typeof(MemoryStatusEx)) };
        return GlobalMemoryStatusEx(ref status) ? (long)status.TotalPhys : 0;
    }

    internal static long LargestGpuMemoryBytes()
    {
        long largest = 0;
        try
        {
            using (var adapters = Registry.LocalMachine.OpenSubKey(@"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"))
            {
                if (adapters == null) { return 0; }
                foreach (string name in adapters.GetSubKeyNames().Where(name => name.Length == 4 && name.All(char.IsDigit)))
                {
                    try
                    {
                        using (var adapter = adapters.OpenSubKey(name))
                        {
                            if (adapter == null) { continue; }
                            largest = Math.Max(largest, ToBytes(adapter.GetValue("HardwareInformation.qwMemorySize")));
                            largest = Math.Max(largest, ToBytes(adapter.GetValue("HardwareInformation.MemorySize")));
                        }
                    }
                    catch (System.Security.SecurityException) { }
                    catch (UnauthorizedAccessException) { }
                }
            }
        }
        catch (System.Security.SecurityException) { }
        catch (UnauthorizedAccessException) { }
        catch (IOException) { }
        return largest;
    }

    internal static long ToBytes(object value)
    {
        if (value is long) { return (long)value; }
        if (value is int) { return unchecked((uint)(int)value); }
        var bytes = value as byte[];
        if (bytes == null) { return 0; }
        if (bytes.Length >= 8) { return BitConverter.ToInt64(bytes, 0); }
        return bytes.Length >= 4 ? BitConverter.ToUInt32(bytes, 0) : 0;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MemoryStatusEx
    {
        public uint Length;
        public uint MemoryLoad;
        public ulong TotalPhys;
        public ulong AvailPhys;
        public ulong TotalPageFile;
        public ulong AvailPageFile;
        public ulong TotalVirtual;
        public ulong AvailVirtual;
        public ulong AvailExtendedVirtual;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GlobalMemoryStatusEx(ref MemoryStatusEx buffer);
}
