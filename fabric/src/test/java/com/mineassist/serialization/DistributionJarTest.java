package com.mineassist.serialization;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipFile;
import net.fabricmc.loader.api.Version;
import net.fabricmc.loader.api.metadata.version.VersionPredicate;

public final class DistributionJarTest {
	private DistributionJarTest() {
	}

	public static void main(String[] args) throws Exception {
		try (ZipFile jar = new ZipFile(args[1])) {
			JsonObject metadata = readJson(jar, "fabric.mod.json");
			if (!metadata.get("id").getAsString().equals("mineassist") || !metadata.get("version").getAsString().equals(args[0])
				|| !metadata.getAsJsonArray("authors").get(0).getAsString().equals("abdhs3")
				|| !metadata.get("license").getAsString().equals("All-Rights-Reserved")) {
				throw new AssertionError("Distribution identity/version/license changed");
			}
			var supported = VersionPredicate.parse(metadata.getAsJsonObject("depends").get("minecraft").getAsString());
			if (!supported.test(Version.parse("1.21.10")) || supported.test(Version.parse("1.21.9")) || supported.test(Version.parse("1.21.11"))) {
				throw new AssertionError("Untested Minecraft versions must not be declared compatible");
			}
			if (!metadata.getAsJsonObject("depends").has("fabric-api")) {
				throw new AssertionError("Fabric API dependency missing");
			}
			if (jar.stream().anyMatch(entry -> entry.getName().endsWith(".jar") || entry.getName().startsWith("net/")
				|| entry.getName().startsWith("com/mineassist/test/") || entry.getName().endsWith("Test.class"))) {
				throw new AssertionError("Third-party mods or test classes were bundled");
			}
			JsonObject korean = readJson(jar, "assets/mineassist/lang/ko_kr.json");
			JsonObject english = readJson(jar, "assets/mineassist/lang/en_us.json");
			if (!korean.keySet().equals(english.keySet()) || !korean.get("hud.mineassist.more").getAsString().equals("채팅에서 전체 보기")) {
				throw new AssertionError("Language parity or UTF-8 Korean text changed");
			}
			if (jar.getEntry("com/mineassist/client/MineAssistClient.class") == null || jar.getEntry("com/mineassist/MineAssist.class") == null) {
				throw new AssertionError("Client/common entrypoints missing from deployable jar");
			}
		}
	}

	private static JsonObject readJson(ZipFile jar, String path) throws Exception {
		var entry = jar.getEntry(path);
		if (entry == null) {
			throw new AssertionError("Distribution resource missing: " + path);
		}
		try (var input = jar.getInputStream(entry)) {
			String json = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(input.readAllBytes())).toString();
			return JsonParser.parseString(json).getAsJsonObject();
		}
	}
}
