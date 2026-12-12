using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;

internal static class AISetupLauncherTest
{
    private static void Main(string[] args)
    {
        string game = Path.Combine(args[0], "수동 AI 설치 한글 게임");
        Directory.CreateDirectory(Path.Combine(game, "mods"));
        string jar = Path.Combine(game, "mods", "MineAssist.jar");
        using (var input = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.TestJar"))
        using (var output = File.Create(jar)) { input.CopyTo(output); }
        Directory.CreateDirectory(Path.Combine(game, "saves"));
        File.WriteAllText(Path.Combine(game, "saves", "보관.txt"), "월드 보관");
        AISetupLauncher.Repair(game, () => { });
        string bundle = Path.Combine(game, "mineassist", "backend", BackendInfo.Version);
        Assert(File.Exists(Path.Combine(bundle, "runtime", "python.exe")), "Python 없는 PC용 런타임 설치");
        var check = AISetupLauncher.Command(game, false, "qwen3:8b-q4_K_M");
        check.CreateNoWindow = true;
        check.RedirectStandardOutput = true;
        check.RedirectStandardError = true;
        check.StandardOutputEncoding = Encoding.UTF8;
        check.EnvironmentVariables["PATH"] = "";
        using (var process = Process.Start(check))
        {
            string output = process.StandardOutput.ReadToEnd() + process.StandardError.ReadToEnd();
            process.WaitForExit();
            Assert(process.ExitCode == 0 && output.Contains("설정 확인 완료"), "외부 Python 없이 Backend 검사");
        }
        var batch = new ProcessStartInfo(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System), "cmd.exe"),
            "/d /c \"\"" + Path.Combine(bundle, "start-backend.cmd") + "\" --check\"")
        { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8 };
        batch.EnvironmentVariables["PATH"] = Environment.GetFolderPath(Environment.SpecialFolder.System);
        batch.EnvironmentVariables["MINEASSIST_LLM_PROVIDER"] = "disabled";
        batch.EnvironmentVariables["MINEASSIST_EMBEDDING_MODEL"] = "";
        using (var process = Process.Start(batch))
        {
            string output = process.StandardOutput.ReadToEnd() + process.StandardError.ReadToEnd();
            process.WaitForExit();
            Assert(process.ExitCode == 0 && output.Contains("설정 확인 완료"), "CMD도 전용 Python으로 검사");
        }
        var install = AISetupLauncher.Command(game, true, "qwen3:8b-q4_K_M");
        Assert(install.Arguments.Contains("--model qwen3:8b-q4_K_M") && install.Arguments.Contains("--game-directory \"" + game + "\""), "선택 모델과 실제 게임 경로 전달");
        var small = AISetupLauncher.Command(game, true, SystemSpecs.Model4B, @"D:\공유\AI 모델\" + SystemSpecs.Model4BFile);
        Assert(small.Arguments.EndsWith("--model " + SystemSpecs.Model4B + " --model-file \"D:\\공유\\AI 모델\\" + SystemSpecs.Model4BFile + "\""), "미세 조정 4B 모델 파일 전달");
        Assert(AISetupLauncher.Command(game, false, SystemSpecs.Model4B).Arguments.EndsWith(" --check"), "검사만 할 때는 모델 인자 없음");
        Assert(!Directory.Exists(Path.Combine(game, "config")), "검사만으로 AI 설정 변경 안 함");
        File.WriteAllText(Path.Combine(bundle, "bundle.py"), "손상 파일");
        int checks = 0;
        try
        {
            AISetupLauncher.Repair(game, () => { if (++checks == 2) { throw new IOException("실행 중"); } });
            throw new Exception("실행 중 복구 허용");
        }
        catch (IOException) { Assert(File.ReadAllText(Path.Combine(bundle, "bundle.py")) == "손상 파일", "복구 취소 시 기존 파일 보존"); }
        AISetupLauncher.Repair(game, () => { });
        Assert(File.ReadAllText(Path.Combine(bundle, "bundle.py")).Contains("validate_bundle"), "Backend 복구");
        Assert(File.ReadAllText(Path.Combine(game, "saves", "보관.txt")) == "월드 보관", "월드 보존");
        File.WriteAllBytes(jar, new byte[] { 1, 2, 3 });
        try { AISetupLauncher.Repair(game, () => { }); throw new Exception("다른 JAR 허용"); }
        catch (IOException error) { Assert(error.Message.Contains("빌드가 다릅니다"), "혼합 빌드 거부"); }
        try { AISetupLauncher.Command(game, true, "arbitrary-model"); throw new Exception("미지원 모델 허용"); }
        catch (IOException) { }
        Console.WriteLine("Manual AI helper install/repair, embedded Python, model/path selection, world preservation and mixed-build checks passed.");
    }

    private static void Assert(bool condition, string label) { if (!condition) { throw new InvalidOperationException(label); } }
}
