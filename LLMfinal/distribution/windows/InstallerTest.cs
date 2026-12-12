using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Web.Script.Serialization;

internal static class InstallerTest
{
    private static void Main(string[] args)
    {
        Assert(Installer.ModelForChoice(System.Windows.Forms.DialogResult.Yes) == "qwen3:8b-q4_K_M", "기본 AI 모델 8B 선택");
        Assert(Installer.ModelForChoice(System.Windows.Forms.DialogResult.No) == "mineassist-qwen3-4b:pick-v4-q4_K_M", "가벼운 선택은 미세 조정 4B");
        Assert(SystemSpecs.ModelArguments(SystemSpecs.Model8B, null) == " --model qwen3:8b-q4_K_M", "8B는 모델 파일 없이 다운로드");
        Assert(SystemSpecs.ModelArguments(SystemSpecs.Model4B, @"C:\공유\AI 모델\" + SystemSpecs.Model4BFile)
            == " --model mineassist-qwen3-4b:pick-v4-q4_K_M --model-file \"C:\\공유\\AI 모델\\" + SystemSpecs.Model4BFile + "\"", "4B 모델 파일 경로 전달");
        foreach (var bad in new[] { new[] { SystemSpecs.Model8B, @"C:\a.gguf" }, new[] { SystemSpecs.Model4B, "C:\\a\" --x" }, new[] { "other:model", null } })
        {
            try { SystemSpecs.ModelArguments(bad[0], bad[1]); throw new Exception("잘못된 모델 인자 허용: " + bad[0]); }
            catch (IOException) { }
        }
        string share = Path.Combine(Path.GetTempPath(), "MineAssist 공유 " + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(Path.Combine(share, "간편 설치"));
        Assert(SystemSpecs.BundledModelFile(Path.Combine(share, "간편 설치")) == null, "모델 파일이 없으면 경로 없음");
        Directory.CreateDirectory(Path.Combine(share, "AI 모델"));
        File.WriteAllText(Path.Combine(share, "AI 모델", SystemSpecs.Model4BFile), "gguf");
        Assert(SystemSpecs.BundledModelFile(Path.Combine(share, "간편 설치")) == Path.Combine(share, "AI 모델", SystemSpecs.Model4BFile), "공유 ZIP의 AI 모델 폴더 찾기");
        Directory.Delete(share, true);
        Assert(Installer.ModelForChoice(System.Windows.Forms.DialogResult.Cancel) == null, "AI 설치 생략");
        const long GiB = 1024L * 1024 * 1024;
        Assert(SystemSpecs.Recommend(32 * GiB, 12 * GiB) == SystemSpecs.Model8B, "12GB 그래픽 메모리는 8B 권장");
        Assert(SystemSpecs.Recommend(16 * GiB, 8 * GiB - 256L * 1024 * 1024) == SystemSpecs.Model8B, "8GB로 판매된 카드는 8B 권장");
        Assert(SystemSpecs.Recommend(32 * GiB, 6 * GiB) == SystemSpecs.Model4B, "6GB 그래픽 메모리는 4B 권장");
        Assert(SystemSpecs.Recommend(16 * GiB, 512L * 1024 * 1024) == SystemSpecs.Model4B, "내장 그래픽은 4B 권장");
        Assert(SystemSpecs.Recommend(16 * GiB, 0) == SystemSpecs.Model8B && SystemSpecs.Recommend(8 * GiB, 0) == SystemSpecs.Model4B, "그래픽 메모리 확인 불가 시 RAM 기준");
        Assert(SystemSpecs.ToBytes(12 * GiB) == 12 * GiB && SystemSpecs.ToBytes(unchecked((int)0x80000000)) == 0x80000000L
            && SystemSpecs.ToBytes(BitConverter.GetBytes(12 * GiB)) == 12 * GiB && SystemSpecs.ToBytes(BitConverter.GetBytes(0x40000000u)) == GiB
            && SystemSpecs.ToBytes("x") == 0, "레지스트리 메모리 값 변환");
        Assert(SystemSpecs.Describe(32 * GiB, 0) == "이 PC: RAM 32GB, 그래픽 메모리 확인 불가", "사양 안내 문구");
        Assert(SystemSpecs.TotalRamBytes() > 0, "RAM 확인");
        string root = Path.Combine(args[0], "한글 경로");
        string minecraft = Path.Combine(root, ".minecraft");
        string game = Path.Combine(root, "MineAssist");
        Directory.CreateDirectory(Path.Combine(minecraft, "mods"));
        Directory.CreateDirectory(Path.Combine(game, "saves"));
        string existingMod = Path.Combine(minecraft, "mods", "existing.jar");
        string existingSave = Path.Combine(game, "saves", "existing-world");
        File.WriteAllText(existingMod, "기존 모드");
        File.WriteAllText(existingSave, "기존 월드");
        string profile = Path.Combine(minecraft, "launcher_profiles.json");
        string storeProfile = Path.Combine(minecraft, "launcher_profiles_microsoft_store.json");
        const string original = "{\"profiles\":{\"existing\":{\"name\":\"기존 설치\"}},\"settings\":{\"keep\":true}}";
        File.WriteAllText(profile, original, Encoding.UTF8);
        File.WriteAllText(storeProfile, original);

        Assert(Install(minecraft, game, () => { }) == "MineAssist 1.21.10", "프로필 표시명");
        string options = Path.Combine(game, "options.txt");
        Assert(File.ReadAllText(options) == "lang:ko_kr\n", "첫 실행은 한국어로 설정");
        string koreanPatch = Directory.GetFiles(Path.Combine(game, "mods"), "koreanpatch-fabric-*.jar").Single();
        using (var input = File.OpenRead(koreanPatch))
        using (var archive = new ZipArchive(input, ZipArchiveMode.Read))
        using (var reader = new StreamReader(archive.GetEntry("fabric.mod.json").Open(), Encoding.UTF8))
        {
            var metadata = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(reader.ReadToEnd());
            Assert((string)metadata["id"] == "koreanpatch", "한글 채팅 입력 모드 설치");
        }
        Assert(File.Exists(Path.Combine(game, "mineassist", "licenses", "KoreanChatPatch", "LICENSE.txt"))
            && File.Exists(Path.Combine(game, "mineassist", "licenses", "KoreanChatPatch", "corresponding-source.zip")), "한글 모드 라이선스와 대응 소스 배포");
        const string customOptions = "lang:en_us\nkey_key.inventory:key.keyboard.r\nguiScale:3\n";
        File.WriteAllText(options, customOptions, new UTF8Encoding(false));
        foreach (string path in new[] { profile, storeProfile })
        {
            var data = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(File.ReadAllText(path));
            var profiles = (Dictionary<string, object>)data["profiles"];
            var added = (Dictionary<string, object>)profiles["mineassist-1.21.10"];
            var existing = (Dictionary<string, object>)profiles["existing"];
            var settings = (Dictionary<string, object>)data["settings"];
            Assert((string)added["gameDir"] == game && (string)existing["name"] == "기존 설치" && (bool)settings["keep"], "런처 설정 보존");
            Assert(File.Exists(Path.Combine(minecraft, "versions", (string)added["lastVersionId"], added["lastVersionId"] + ".json")), "Fabric 버전 등록");
        }
        Assert(File.Exists(Path.Combine(minecraft, "libraries", "net", "fabricmc", "fabric-loader", "0.17.3", "fabric-loader-0.17.3.jar")), "Fabric 미설치 PC의 Loader 설치");
        Assert(File.Exists(Path.Combine(minecraft, "versions", "1.21.10", "1.21.10.json")), "Minecraft 1.21.10 미설치 PC의 버전 등록");
        using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.Payload"))
        using (var archive = new ZipArchive(payload, ZipArchiveMode.Read))
        {
            foreach (var entry in archive.Entries.Where(entry => entry.FullName.StartsWith("launcher/", StringComparison.Ordinal)))
            {
                using (var input = entry.Open())
                using (var bytes = new MemoryStream())
                {
                    input.CopyTo(bytes);
                    Assert(File.ReadAllBytes(Path.Combine(minecraft, entry.FullName.Substring(9))).SequenceEqual(bytes.ToArray()), "Fabric 라이브러리 설치 내용");
                }
            }
        }
        Assert(File.ReadAllText(existingMod) == "기존 모드" && File.ReadAllText(existingSave) == "기존 월드", "기존 모드와 월드 보존");
        string installedProfile = File.ReadAllText(profile);
        string jar = Path.Combine(game, "mods", "MineAssist.jar");
        File.WriteAllText(jar, "손상 파일");
        Assert(Install(minecraft, game, () => { }) == "MineAssist 1.21.10", "재설치");
        Assert(File.ReadAllText(profile) == installedProfile && new FileInfo(jar).Length > 10000, "재설치 시 프로필 유지 및 JAR 복구");
        Assert(File.ReadAllText(options) == customOptions, "재설치 시 기존 언어·키·화면 설정 보존");

        int attempts = 0;
        File.WriteAllText(jar, "복구할 내용");
        File.WriteAllText(storeProfile, original);
        try
        {
            Install(minecraft, game, () => { if (++attempts == 2) { File.WriteAllText(storeProfile, "{}"); } });
            throw new InvalidOperationException("동시 프로필 변경을 거부해야 합니다.");
        }
        catch (IOException)
        {
            Assert(File.ReadAllText(jar) == "복구할 내용" && File.ReadAllText(storeProfile) == "{}", "부분 설치 되돌리기");
        }

        string bundle = Directory.GetDirectories(Path.Combine(game, "mineassist", "backend"))[0];
        string python = Path.Combine(bundle, "runtime", "python.exe");
        var start = new ProcessStartInfo(python, "-I -B -X utf8 \"" + Path.Combine(bundle, "bundle.py") + "\" --check")
        {
            WorkingDirectory = Path.GetDirectoryName(python), UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardOutput = true, StandardOutputEncoding = Encoding.UTF8
        };
        start.EnvironmentVariables["PATH"] = "";
        start.EnvironmentVariables["MINEASSIST_LLM_PROVIDER"] = "disabled";
        start.EnvironmentVariables["MINEASSIST_EMBEDDING_MODEL"] = "";
        using (var process = Process.Start(start))
        {
            string output = process.StandardOutput.ReadToEnd();
            process.WaitForExit();
            Assert(process.ExitCode == 0 && output.Contains("설정 확인 완료"), "내장 Python 실행과 한국어 출력");
        }
        start.Arguments = "-I -B -X utf8 \"" + Path.Combine(bundle, "ai-setup.py") + "\" --game-directory \"" + game + "\" --check";
        using (var process = Process.Start(start))
        {
            string output = process.StandardOutput.ReadToEnd();
            process.WaitForExit();
            Assert(process.ExitCode == 0 && output.Contains("내장 지식 자료") && !File.Exists(Path.Combine(game, "config", "mineassist.json")), "AI 설치 전용 Python 검사 및 설정 보존");
        }
        Console.WriteLine("Installer profile, reinstall, rollback and bundled Python checks passed.");
    }

    private static string Install(string minecraft, string game, Action check)
    {
        using (var payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("MineAssist.Payload"))
        {
            return Installer.Install(minecraft, game, payload, check);
        }
    }

    private static void Assert(bool condition, string label)
    {
        if (!condition) { throw new InvalidOperationException(label); }
    }
}
