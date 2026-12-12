package com.mineassist.ui;

import java.text.Normalizer;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.Component;

/** Keybind Components are resolved by the receiving client, including remapped keys. */
public final class ControlHelp {
	private static final Pattern QUESTION = Pattern.compile(
		"조작(?:키|법)|단축키|키보드|(?:무슨|어떤|어느)\\s*키|(?<![가-힣])키(?:가|는|를|로|\\s*뭐)|[a-z]\\s*키"
		+ "|(?:인벤(?:토리)?|가방|달리기|웅크리기|아이템\\s*버리기|보조\\s*손).{0,12}(?:열|누르|키|버튼)"
		+ "|아이템.{0,8}버리|(?:달리기|웅크리기).{0,8}어떻게|[qef](?:랑|와|하고)[qef]"
		+ "|\\b(?:controls?|keybinds?|hotkeys?|keyboard)\\b");
	private ControlHelp() { }

	public static boolean matches(String question) {
		return question != null && QUESTION.matcher(Normalizer.normalize(question, Normalizer.Form.NFKC).toLowerCase(Locale.ROOT)).find();
	}

	public static List<Component> lines() {
		return List.of(
			Component.translatable("command.mineassist.controls.header"),
			Component.translatable("command.mineassist.controls.move", key("up"), key("left"), key("down"), key("right")),
			Component.translatable("command.mineassist.controls.motion", key("jump"), key("sprint"), key("sneak")),
			Component.translatable("command.mineassist.controls.mouse", key("attack"), key("use")),
			Component.translatable("command.mineassist.controls.items", key("inventory"), key("drop"), key("swapOffhand")),
			Component.translatable("command.mineassist.controls.chat", key("chat"), key("command"), Component.keybind("key.mineassist.open")),
			Component.translatable("command.mineassist.controls.settings"));
	}

	private static Component key(String action) { return Component.keybind("key." + action); }

	public static int show(CommandSourceStack source) {
		lines().forEach(line -> source.sendSuccess(() -> line, false));
		return 1;
	}
}
