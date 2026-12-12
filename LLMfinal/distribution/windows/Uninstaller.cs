using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Management;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

internal static class Uninstaller
{
    private const string Title = "MineAssist 간편 삭제";
    private static readonly JavaScriptSerializer Json = new JavaScriptSerializer { MaxJsonLength = 8 * 1024 * 1024 };
    private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);
    // Both 4B models (MineAssist fine-tuned, stock Qwen3) go with the 4B box; same names as SystemSpecs in Installer.cs.
    internal static readonly string[] Models = { "mineassist-qwen3-4b:pick-v4-q4_K_M", "qwen3:4b-instruct-2507-q4_K_M", "qwen3:8b-q4_K_M" };

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        string minecraft = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), ".minecraft");
        using (var form = new Form { Text = Title, Width = 650, Height = 390, StartPosition = FormStartPosition.CenterScreen, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false })
        {
            var folder = new TextBox { Left = 20, Top = 48, Width = 490, Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "MineAssist", "Minecraft") };
            var browse = new Button { Left = 520, Top = 46, Width = 90, Text = "폴더 선택" };
            browse.Click += (sender, args) => { using (var dialog = new FolderBrowserDialog()) { if (dialog.ShowDialog() == DialogResult.OK) { folder.Text = dialog.SelectedPath; } } };
            var mod = new CheckBox { Left = 20, Top = 90, Width = 580, Text = "이 게임 폴더의 MineAssist·전용 Backend·Python 제거", Checked = true };
            var small = new CheckBox { Left = 20, Top = 125, Width = 580, Text = "공유 Ollama의 4B 모델 제거 (MineAssist 4B·Qwen3 4B, 다른 앱에서도 사용 불가)" };
            var large = new CheckBox { Left = 20, Top = 160, Width = 580, Text = "공유 Ollama의 Qwen3 8B 모델 제거 (다른 앱에서도 사용 불가)" };
            var app = new CheckBox { Left = 20, Top = 195, Width = 580, Text = "Ollama 공식 제거 프로그램 열기 (다른 AI 앱에도 영향)" };
            var remove = new Button { Left = 475, Top = 285, Width = 135, Height = 36, Text = "선택 항목 삭제" };
            form.Controls.AddRange(new Control[] { new Label { Left = 20, Top = 18, Width = 590, Text = "Minecraft와 런처, MineAssist Backend를 종료한 뒤 사용하세요." }, folder, browse, mod, small, large, app,
                new Label { Left = 20, Top = 235, Width = 590, Height = 40, Text = "월드·스크린샷·설정·추가 모드와 공용 Fabric/게임 파일은 보관합니다.\n변경된 Backend 파일은 남기며, 모델은 체크한 항목만 제거합니다." }, remove });
            remove.Click += (sender, args) =>
            {
                if (!mod.Checked && !small.Checked && !large.Checked && !app.Checked) { return; }
                if (MessageBox.Show("체크한 항목을 삭제할까요?\n모델을 삭제하면 다시 사용할 때 다운로드해야 합니다.\nOllama 앱 제거를 선택하면 공식 제거 창에서 최종 확인합니다.", Title, MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) { return; }
                remove.Enabled = false;
                try
                {
                    string result;
                    using (var mutex = new Mutex(false, @"Local\MineAssistWindowsSetup"))
                    {
                        bool held;
                        try { held = mutex.WaitOne(0); } catch (AbandonedMutexException) { held = true; }
                        if (!held) { throw new IOException("다른 MineAssist 설치·삭제 창을 먼저 닫아 주세요."); }
                        try
                        {
                            string game = Path.GetFullPath(folder.Text);
                            CheckClosed(game);
                            var report = new List<string>();
                            if (mod.Checked) { report.Add(RemoveGame(minecraft, game, () => CheckClosed(game))); }
                            string ollama = FindOllama();
                            foreach (string model in SelectedModels(small.Checked, large.Checked))
                            {
                                try { RemoveModel(ollama, model, RunOllama); report.Add("모델 제거 완료: " + model); }
                                catch (Exception error) { report.Add("모델 제거 미완료: " + model + " — " + error.Message); }
                            }
                            if (app.Checked)
                            {
                                string official = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Ollama", "unins000.exe");
                                if (File.Exists(official)) { Process.Start(new ProcessStartInfo(official) { UseShellExecute = true }); report.Add("Ollama 공식 제거 창을 열었습니다. 해당 창에서 제거를 완료하세요."); }
                                else { Process.Start("ms-settings:appsfeatures"); report.Add("Windows 설치된 앱 화면을 열었습니다. Ollama가 있으면 찾아 제거하세요."); }
                            }
                            result = string.Join("\n\n", report);
                        }
                        finally { mutex.ReleaseMutex(); }
                    }
                    MessageBox.Show(result + "\n\n월드·설정 등 보관한 파일과 이 삭제 EXE는 남아 있습니다.", Title, MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
                catch (Exception error) { MessageBox.Show("삭제를 완료하지 못했습니다.\n" + error.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error); }
                finally { remove.Enabled = true; }
            };
            Application.Run(form);
        }
    }

    internal static string[] SelectedModels(bool small, bool large)
    {
        return Models.Where((model, index) => index < 2 ? small : large).ToArray();
    }

    internal static void RemoveModel(string executable, string model, Action<string, string> run)
    {
        if (!Models.Contains(model)) { throw new IOException("지원하지 않는 모델 삭제 요청입니다."); }
        if (string.IsNullOrEmpty(executable)) { throw new IOException("Ollama 실행 파일을 찾지 못했습니다. 설치된 Ollama의 경로를 확인하세요."); }
        run(executable, model);
    }

    private static string FindOllama()
    {
        string usual = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "Ollama", "ollama.exe");
        if (File.Exists(usual)) { return usual; }
        foreach (string directory in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            try { string path = Path.Combine(directory.Trim('"'), "ollama.exe"); if (File.Exists(path)) { return Path.GetFullPath(path); } }
            catch (ArgumentException) { }
        }
        return null;
    }

    private static void RunOllama(string executable, string model)
    {
        var start = new ProcessStartInfo(executable, "rm " + model) { UseShellExecute = false, CreateNoWindow = true };
        start.EnvironmentVariables["OLLAMA_HOST"] = "127.0.0.1:11434";
        using (var process = Process.Start(start))
        {
            if (!process.WaitForExit(30000)) { throw new IOException("삭제 명령 응답이 지연됐습니다. Ollama 상태와 모델 목록을 확인하세요."); }
            if (process.ExitCode != 0) { throw new IOException("Ollama 실행 여부와 모델 목록을 확인하세요. 이미 없는 모델도 이 안내가 나올 수 있습니다."); }
        }
    }

    private static void CheckClosed(string game)
    {
        using (var query = new ManagementObjectSearcher("SELECT Name, ExecutablePath, CommandLine FROM Win32_Process"))
        using (var processes = query.Get())
        {
            foreach (ManagementObject process in processes)
            {
                using (process)
                {
                    string name = Convert.ToString(process["Name"]);
                    string command = Convert.ToString(process["CommandLine"]);
                    string executable = Convert.ToString(process["ExecutablePath"]);
                    if (name.Equals("MinecraftLauncher.exe", StringComparison.OrdinalIgnoreCase) || name.Equals("Minecraft.exe", StringComparison.OrdinalIgnoreCase)
                        || (name.StartsWith("java", StringComparison.OrdinalIgnoreCase) || name.StartsWith("python", StringComparison.OrdinalIgnoreCase))
                        && (command.IndexOf(game, StringComparison.OrdinalIgnoreCase) >= 0 || executable.StartsWith(game + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase)))
                    { throw new IOException("Minecraft·런처·이 폴더의 Backend를 종료하고 다시 시도하세요. 실행 중인 프로그램을 강제 종료하지 않습니다."); }
                }
            }
        }
    }

    internal static string RemoveGame(string minecraft, string game, Action checkClosed)
    {
        game = Path.GetFullPath(game);
        CheckPath(game);
        checkClosed();
        var expected = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.Removal"))
        using (var reader = new StreamReader(stream, Utf8))
        {
            var embedded = Json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
            foreach (var pair in (Dictionary<string, object>)embedded["files"]) { expected[pair.Key] = (string)pair.Value; }
            // Older same-version bundles carry their own file hashes. Restrict these to Backend files.
            string backends = Child(game, "mineassist/backend");
            if (Directory.Exists(backends))
            {
                foreach (string directory in Directory.GetDirectories(backends))
                {
                    CheckPath(directory);
                    if (!Regex.IsMatch(Path.GetFileName(directory), @"^\d+\.\d+\.\d+$")) { continue; }
                    string prefix = "mineassist/backend/" + Path.GetFileName(directory) + "/";
                    string manifestPath = Child(game, prefix + "manifest.json");
                    if (!File.Exists(manifestPath)) { continue; }
                    var manifest = ReadJson(manifestPath);
                    object version;
                    if (!manifest.TryGetValue("backendVersion", out version) || (string)version != Path.GetFileName(directory)) { continue; }
                    foreach (var pair in (Dictionary<string, object>)manifest["files"])
                    { ValidateRelative(pair.Key); expected[prefix + pair.Key] = (string)pair.Value; }
                    expected[prefix + "manifest.json"] = Hash(manifestPath);
                    foreach (var pair in (Dictionary<string, object>)embedded["runtime"])
                    { ValidateRelative(pair.Key); expected[prefix + "runtime/" + pair.Key] = (string)pair.Value; }
                }
            }
        }
        // Recognize earlier manually named MineAssist JARs without touching unrelated mods.
        string mods = Child(game, "mods");
        if (Directory.Exists(mods))
        {
            foreach (string jar in Directory.GetFiles(mods, "*.jar"))
            {
                CheckPath(jar);
                if (!Path.GetFileName(jar).StartsWith("mineassist", StringComparison.OrdinalIgnoreCase)) { continue; }
                try
                {
                    using (var input = File.OpenRead(jar))
                    using (var zip = new ZipArchive(input, ZipArchiveMode.Read))
                    {
                        var entry = zip.GetEntry("fabric.mod.json");
                        if (entry == null || entry.Length > 65536) { continue; }
                        using (var reader = new StreamReader(entry.Open(), Utf8))
                        {
                            var info = Json.Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
                            object id;
                            if (info.TryGetValue("id", out id) && (string)id == "mineassist") { expected["mods/" + Path.GetFileName(jar)] = Hash(jar); }
                        }
                    }
                }
                catch (InvalidDataException) { }
            }
        }
        // Validate every target before the first mutation; never recursively delete a directory.
        var targets = expected.Select(pair => new { Path = Child(game, pair.Key), Digest = pair.Value }).ToArray();
        if (targets.Any(item => !Regex.IsMatch(item.Digest, "^[a-f0-9]{64}$"))) { throw new IOException("삭제 정보의 해시가 잘못되었습니다."); }
        var profiles = PrepareProfiles(minecraft, game);
        checkClosed();
        foreach (var profile in profiles)
        {
            if (!File.ReadAllBytes(profile.Item1).SequenceEqual(profile.Item2)) { throw new IOException("런처 설정이 바뀌었습니다. 런처를 닫고 다시 실행하세요."); }
        }
        int removed = 0, kept = 0;
        foreach (var item in targets)
        {
            CheckPath(item.Path);
            if (!File.Exists(item.Path)) { continue; }
            if (Hash(item.Path) != item.Digest) { kept++; continue; }
            File.Delete(item.Path); removed++;
        }
        foreach (var profile in profiles)
        {
            CheckPath(profile.Item1);
            if (!File.ReadAllBytes(profile.Item1).SequenceEqual(profile.Item2)) { throw new IOException("파일 삭제 후 런처 설정이 바뀌었습니다. 삭제기를 다시 실행해 프로필 정리를 완료하세요."); }
            string temporary = profile.Item1 + ".mineassist-" + Guid.NewGuid().ToString("N");
            try { File.WriteAllBytes(temporary, profile.Item3); File.Replace(temporary, profile.Item1, null); }
            finally { if (File.Exists(temporary)) { File.Delete(temporary); } }
        }
        return "MineAssist 파일 " + removed + "개 제거, 변경된 파일 " + kept + "개 보관.\n해당 게임 폴더를 가리키는 MineAssist 런처 프로필만 제거했습니다.\n월드·설정·추가 파일과 공용 Fabric API·Loader·게임 라이브러리는 보관합니다.";
    }

    private static List<Tuple<string, byte[], byte[]>> PrepareProfiles(string minecraft, string game)
    {
        var result = new List<Tuple<string, byte[], byte[]>>();
        foreach (string name in new[] { "launcher_profiles.json", "launcher_profiles_microsoft_store.json" })
        {
            string path = Child(minecraft, name);
            if (!File.Exists(path)) { continue; }
            if (new FileInfo(path).Length > Json.MaxJsonLength) { throw new IOException("런처 설정 파일이 너무 큽니다."); }
            byte[] previous = File.ReadAllBytes(path);
            if (previous.Length > Json.MaxJsonLength) { throw new IOException("런처 설정 파일이 너무 큽니다."); }
            var data = Json.Deserialize<Dictionary<string, object>>(Utf8.GetString(previous).TrimStart('\uFEFF'));
            object value;
            if (!data.TryGetValue("profiles", out value)) { continue; }
            var profiles = (Dictionary<string, object>)value;
            if (!profiles.TryGetValue("mineassist-1.21.10", out value)) { continue; }
            var profile = (Dictionary<string, object>)value;
            object directory;
            if (!profile.TryGetValue("gameDir", out directory) || !string.Equals(Path.GetFullPath((string)directory).TrimEnd('\\'), game.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase)) { continue; }
            object version;
            if (!profile.TryGetValue("lastVersionId", out version) || !Regex.IsMatch((string)version, @"^mineassist-fabric-loader-[0-9.]+-1\.21\.10$")) { continue; }
            profiles.Remove("mineassist-1.21.10");
            object selected;
            if (data.TryGetValue("selectedProfile", out selected) && (string)selected == "mineassist-1.21.10")
            {
                if (profiles.Count == 0) { data.Remove("selectedProfile"); }
                else { data["selectedProfile"] = profiles.Keys.First(); }
            }
            result.Add(Tuple.Create(path, previous, Utf8.GetBytes(Json.Serialize(data))));
        }
        return result;
    }

    private static Dictionary<string, object> ReadJson(string path)
    {
        if (new FileInfo(path).Length > Json.MaxJsonLength) { throw new IOException("설정 파일이 너무 큽니다."); }
        return Json.Deserialize<Dictionary<string, object>>(File.ReadAllText(path, Utf8).TrimStart('\uFEFF'));
    }

    internal static string Hash(string path)
    {
        using (var input = File.OpenRead(path))
        using (var sha = SHA256.Create()) { return BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "").ToLowerInvariant(); }
    }

    private static void ValidateRelative(string name)
    {
        if (name.Split('/').Any(part => part.Length == 0 || part == "." || part == ".." || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0)) { throw new IOException("삭제 정보에 잘못된 경로가 있습니다."); }
    }

    private static string Child(string root, string name)
    {
        ValidateRelative(name);
        string fullRoot = Path.GetFullPath(root).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        string path = Path.GetFullPath(Path.Combine(fullRoot, name.Replace('/', Path.DirectorySeparatorChar)));
        if (!path.StartsWith(fullRoot, StringComparison.OrdinalIgnoreCase)) { throw new IOException("삭제 범위를 벗어난 경로입니다."); }
        CheckPath(path);
        return path;
    }

    private static void CheckPath(string path)
    {
        for (string current = Path.GetFullPath(path); current != null; current = Path.GetDirectoryName(current))
        {
            try { if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0) { throw new IOException("링크 경로는 삭제하지 않습니다: " + current); } }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
        }
    }
}
