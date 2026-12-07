using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Threading;
using System.Windows.Forms;

internal static class AISetupLauncher
{
    private const string Version = BackendInfo.Version;
    private const string Title = "MineAssist 수동 설치 · Backend와 AI 준비";

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        using (var form = new Form { Text = Title, Width = 690, Height = 365, StartPosition = FormStartPosition.CenterScreen, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false })
        {
            var folder = new TextBox { Left = 20, Top = 65, Width = 525, Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), ".minecraft") };
            var browse = new Button { Left = 555, Top = 63, Width = 95, Text = "폴더 선택" };
            browse.Click += (sender, args) => { using (var picker = new FolderBrowserDialog()) { if (picker.ShowDialog() == DialogResult.OK) { folder.Text = picker.SelectedPath; } } };
            var model = new ComboBox { Left = 20, Top = 125, Width = 630, DropDownStyle = ComboBoxStyle.DropDownList };
            long ram = SystemSpecs.TotalRamBytes();
            long gpu = SystemSpecs.LargestGpuMemoryBytes();
            bool prefer8B = SystemSpecs.Recommend(ram, gpu) == SystemSpecs.Model8B;
            model.Items.Add("Qwen3 8B · 답변 정확도 높음 · 약 5.2GB · 그래픽 메모리 8GB 이상" + (prefer8B ? " · 이 PC 권장" : ""));
            model.Items.Add("MineAssist 4B (Qwen3 4B 미세 조정) · 가벼움 · 약 2.5GB · 그래픽 메모리 8GB 미만 또는 그래픽 카드 없음" + (prefer8B ? "" : " · 이 PC 권장"));
            model.SelectedIndex = prefer8B ? 0 : 1;
            var repair = new Button { Left = 20, Top = 255, Width = 270, Height = 38, Text = "Backend만 설치·복구 및 검사" };
            var ai = new Button { Left = 310, Top = 255, Width = 340, Height = 38, Text = "Backend 준비 + Ollama·모델 설치" };
            form.Controls.AddRange(new Control[] { new Label { Left = 20, Top = 15, Width = 630, Height = 40, Text = "Minecraft와 런처·Backend를 종료하세요.\n받은 파일의 폴더가 아니라 실제 Fabric 프로필의 게임 폴더를 선택하세요." }, folder, browse,
                new Label { Left = 20, Top = 103, Width = 630, Text = "AI 모델 선택 · " + SystemSpecs.Describe(ram, gpu) + " (Backend만 검사할 때는 다운로드하지 않습니다)" }, model,
                new Label { Left = 20, Top = 170, Width = 630, Height = 70, Text = "이 배포물의 MineAssist.jar가 선택한 폴더의 mods에 있어야 합니다.\nBackend·전용 Python을 설치하거나 복구합니다. Fabric은 따로 준비하세요.\nAI 설치는 인터넷과 약 15~20GB 여유 공간이 필요하며 설치 창에서 확인합니다.\n월드·다른 모드는 보관합니다. 별도의 Python 설치는 필요하지 않습니다." }, repair, ai });
            Action<bool> execute = installAI =>
            {
                repair.Enabled = ai.Enabled = false;
                try
                {
                    using (var mutex = new Mutex(false, @"Local\MineAssistWindowsSetup"))
                    {
                        bool held;
                        try { held = mutex.WaitOne(0); } catch (AbandonedMutexException) { held = true; }
                        if (!held) { throw new IOException("다른 MineAssist 설치·삭제 창을 먼저 닫아 주세요."); }
                        try
                        {
                            Installer.CheckLauncherClosed();
                            string game = Path.GetFullPath(folder.Text);
                            Repair(game, Installer.CheckLauncherClosed);
                            string selected = model.SelectedIndex == 0 ? SystemSpecs.Model8B : SystemSpecs.Model4B;
                            string modelFile = selected == SystemSpecs.Model4B ? SystemSpecs.BundledModelFile(AppDomain.CurrentDomain.BaseDirectory) : null;
                            var start = Command(game, installAI, selected, modelFile);
                            if (!installAI) { start.RedirectStandardOutput = true; start.RedirectStandardError = true; start.CreateNoWindow = true; }
                            using (var process = Process.Start(start))
                            {
                                string output = installAI ? "" : process.StandardOutput.ReadToEnd() + process.StandardError.ReadToEnd();
                                process.WaitForExit();
                                if (process.ExitCode != 0) { throw new IOException("설정을 완료하지 못했습니다. 설치 창의 오류와 폴더를 확인하세요.\n" + output); }
                            }
                            MessageBox.Show(installAI ? "설정 창의 실제 답변 생성·저장 완료 여부를 확인하세요.\nMinecraft를 다시 실행하고 /ai status로 분석 서버와 AI 상태를 각각 확인하세요."
                                : "Backend와 전용 Python 검사 완료. Ollama·모델은 설치하지 않았습니다.\nFabric 프로필로 싱글플레이에 들어가 /ai status를 확인하세요.\nAI 답변도 사용하려면 Ollama·모델 설치 버튼을 누르세요.", Title);
                        }
                        finally { mutex.ReleaseMutex(); }
                    }
                }
                catch (Exception error) { MessageBox.Show(error.Message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error); }
                finally { repair.Enabled = ai.Enabled = true; }
            };
            repair.Click += (sender, args) => execute(false);
            ai.Click += (sender, args) => execute(true);
            Application.Run(form);
        }
    }

    internal static void Repair(string game, Action checkClosed)
    {
        checkClosed();
        string jar = Installer.ChildPath(game, "mods/MineAssist.jar");
        using (var expected = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.ModHash")))
        using (var sha = SHA256.Create())
        {
            if (!File.Exists(jar)) { throw new IOException("선택한 게임 폴더의 mods에 MineAssist.jar가 없습니다. 먼저 이 공유 묶음의 mods 폴더를 복사하세요."); }
            using (var input = File.OpenRead(jar))
            {
                string actual = BitConverter.ToString(sha.ComputeHash(input)).Replace("-", "").ToLowerInvariant();
                if (actual != expected.ReadToEnd().Trim()) { throw new IOException("이 도우미와 MineAssist.jar의 빌드가 다릅니다. 같은 공유 ZIP의 mods와 도우미를 사용하세요."); }
            }
        }
        var changes = new List<Installer.FileChange>();
        bool committed = false;
        try
        {
            using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.AIBackend"))
            using (var archive = new ZipArchive(input, ZipArchiveMode.Read))
            {
                foreach (var entry in archive.Entries)
                {
                    if (!entry.FullName.StartsWith("mineassist/backend/" + Version + "/", StringComparison.Ordinal)) { throw new IOException("Backend 설치 묶음의 경로가 잘못되었습니다."); }
                    using (var file = entry.Open())
                    using (var bytes = new MemoryStream())
                    {
                        file.CopyTo(bytes);
                        changes.Add(new Installer.FileChange(Installer.ChildPath(game, entry.FullName), bytes.ToArray()));
                    }
                }
            }
            foreach (var change in changes) { change.Stage(); }
            checkClosed();
            foreach (var change in changes) { change.Apply(); }
            committed = true;
        }
        catch (Exception error)
        {
            bool failed = false;
            foreach (var change in Enumerable.Reverse(changes))
            {
                try { change.RollBack(); }
                catch (IOException) { failed = true; }
                catch (UnauthorizedAccessException) { failed = true; }
            }
            throw new IOException("Backend 설치·복구를 완료하지 못했습니다. " +
                (failed ? "일부 복구에 실패했습니다. .mineassist-*.bak 백업을 보관하세요.\n" : "\n") + error.Message, error);
        }
        finally { foreach (var change in changes) { change.Cleanup(committed); } }
    }

    internal static ProcessStartInfo Command(string game, bool installAI, string model, string modelFile = null)
    {
        string modelArguments = SystemSpecs.ModelArguments(model, modelFile);
        string bundle = Installer.ChildPath(game, "mineassist/backend/" + Version);
        string script = Path.Combine(bundle, installAI ? "ai-setup.py" : "bundle.py");
        string args = "-I -B -X utf8 \"" + script + "\"" + (installAI ? " --game-directory \"" + game + "\"" + modelArguments : " --check");
        var start = new ProcessStartInfo(Path.Combine(bundle, "runtime", "python.exe"), args) { WorkingDirectory = bundle, UseShellExecute = false };
        start.EnvironmentVariables["MINEASSIST_LLM_PROVIDER"] = "disabled";
        start.EnvironmentVariables["MINEASSIST_EMBEDDING_MODEL"] = "";
        return start;
    }
}
