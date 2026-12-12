using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

internal static class UninstallerTest
{
    private static void Main(string[] args)
    {
        string root = Path.GetFullPath(Path.Combine(args[0], "삭제 검사 한글"));
        string minecraft = Path.Combine(root, ".minecraft");
        string game = Path.Combine(root, "전용 게임");
        Directory.CreateDirectory(minecraft);
        Directory.CreateDirectory(Path.Combine(game, "saves"));
        Directory.CreateDirectory(Path.Combine(game, "config"));
        File.WriteAllText(Path.Combine(game, "saves", "보관 월드"), "월드");
        File.WriteAllText(Path.Combine(game, "config", "mineassist.json"), "{\"ollamaModel\":\"qwen3:8b-q4_K_M\"}");
        string profile = Path.Combine(minecraft, "launcher_profiles.json");
        File.WriteAllText(profile, "{\"profiles\":{\"other\":{\"name\":\"기존 프로필\"}},\"settings\":{\"keep\":true}}", Encoding.UTF8);
        using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.Payload")) { Installer.Install(minecraft, game, payload, () => { }); }
        string bundle = Directory.GetDirectories(Path.Combine(game, "mineassist", "backend"))[0];
        string modified = Path.Combine(bundle, "backend", "mineassist_backend", "__init__.py");
        File.WriteAllText(modified, "사용자 수정");
        string extra = Path.Combine(bundle, "추가 파일.txt");
        File.WriteAllText(extra, "보관");
        string otherMod = Path.Combine(game, "mods", "other.jar");
        File.WriteAllText(otherMod, "기존 모드");
        string jar = Path.Combine(game, "mods", "MineAssist.jar");
        try { Uninstaller.RemoveGame(minecraft, game, () => { throw new IOException("실행 중"); }); throw new Exception("실행 중 삭제 허용"); }
        catch (IOException) { Assert(File.Exists(jar), "실행 중에는 삭제하지 않음"); }

        string result = Uninstaller.RemoveGame(minecraft, game, () => { });
        Assert(result.Contains("보관"), "한국어 결과");
        Assert(!File.Exists(jar) && !File.Exists(Path.Combine(bundle, "runtime", "python.exe")), "모드와 전용 Python 제거");
        Assert(File.Exists(modified) && File.Exists(extra), "변경·추가 파일 보존");
        Assert(File.Exists(Path.Combine(game, "saves", "보관 월드")) && File.Exists(Path.Combine(game, "config", "mineassist.json")), "월드와 설정 보존");
        Assert(File.Exists(otherMod) && File.Exists(Path.Combine(game, "mods", "Fabric-API.jar")), "다른 모드와 공용 API 보존");
        Assert(Directory.GetFiles(Path.Combine(minecraft, "libraries"), "*.jar", SearchOption.AllDirectories).Length > 0, "공용 라이브러리 보존");
        var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(profile));
        var profiles = (Dictionary<string, object>)data["profiles"];
        Assert(profiles.ContainsKey("other") && !profiles.ContainsKey("mineassist-1.21.10"), "해당 프로필만 삭제");
        Uninstaller.RemoveGame(minecraft, game, () => { });

        string legacy = Path.Combine(game, "mineassist", "backend", "0.19.1");
        Directory.CreateDirectory(legacy);
        string legacyFile = Path.Combine(legacy, "bundle.py");
        File.WriteAllText(legacyFile, "이전 배포 파일");
        File.WriteAllText(Path.Combine(legacy, "manifest.json"), "{\"backendVersion\":\"0.19.1\",\"files\":{\"bundle.py\":\"" + Uninstaller.Hash(legacyFile) + "\"}}");
        Uninstaller.RemoveGame(minecraft, game, () => { });
        Assert(!File.Exists(legacyFile), "이전 버전 Backend 검사 정보 지원");

        string runtime = Path.Combine(bundle, "runtime");
        Assert(Directory.GetFileSystemEntries(runtime).Length == 0, "테스트 runtime 폴더 비어 있음");
        Directory.Delete(runtime);
        string outside = Path.Combine(root, "외부 보관");
        Directory.CreateDirectory(outside);
        string outsideFile = Path.Combine(outside, "python.exe");
        File.WriteAllText(outsideFile, "외부 파일");
        using (var command = Process.Start(new ProcessStartInfo("cmd.exe", "/c mklink /J \"" + runtime + "\" \"" + outside + "\"") { UseShellExecute = false, CreateNoWindow = true }))
        { command.WaitForExit(); Assert(command.ExitCode == 0, "junction fixture 생성"); }
        try { Uninstaller.RemoveGame(minecraft, game, () => { }); throw new Exception("링크 경로 허용"); }
        catch (IOException) { Assert(File.ReadAllText(outsideFile) == "외부 파일", "링크 외부 파일 보존"); }
        Assert((File.GetAttributes(runtime) & FileAttributes.ReparsePoint) != 0, "junction만 해제");
        Directory.Delete(runtime);

        // An untrusted old bundle manifest cannot direct deletion outside its directory.
        string manifest = Path.Combine(bundle, "manifest.json");
        File.WriteAllText(manifest, "{\"backendVersion\":\"0.19.2\",\"files\":{\"../../../../saves/보관 월드\":\"" + new string('0', 64) + "\"}}");
        try { Uninstaller.RemoveGame(minecraft, game, () => { }); throw new Exception("경로 이탈 허용"); }
        catch (IOException) { Assert(File.Exists(Path.Combine(game, "saves", "보관 월드")), "악성 manifest 경로 거부"); }
        File.Delete(manifest);

        Assert(Uninstaller.SelectedModels(false, false).Length == 0, "모델 기본 미선택");
        Assert(Uninstaller.SelectedModels(false, true).SequenceEqual(new[] { "qwen3:8b-q4_K_M" }), "8B만 선택");
        Assert(Uninstaller.SelectedModels(true, false).SequenceEqual(new[] { "mineassist-qwen3-4b:pick-v4-q4_K_M", "qwen3:4b-instruct-2507-q4_K_M" }), "4B는 미세 조정·원본 모두 선택");
        Assert(Uninstaller.Models.SequenceEqual(SystemSpecs.Models), "설치기와 같은 모델 목록");
        string called = null;
        Uninstaller.RemoveModel("fake-ollama", "qwen3:8b-q4_K_M", (exe, model) => { called = model; });
        Assert(called == "qwen3:8b-q4_K_M", "모델 삭제 명령 선택 전달");
        try { Uninstaller.RemoveModel("fake", "unrelated:model", (exe, model) => { throw new Exception("호출 금지"); }); throw new Exception("미지원 모델 허용"); }
        catch (IOException) { }
        Console.WriteLine("Uninstaller removal, repeat, world/config/shared-file preservation, traversal and model-selection checks passed.");
    }

    private static void Assert(bool value, string label) { if (!value) { throw new InvalidOperationException(label); } }
}
