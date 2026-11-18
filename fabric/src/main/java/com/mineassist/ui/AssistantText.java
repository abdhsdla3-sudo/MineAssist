package com.mineassist.ui;

import com.mineassist.dto.KnowledgeSourceDto;
import java.net.URI;
import java.util.Set;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.ClickEvent;
import net.minecraft.network.chat.Component;

public final class AssistantText {
	private AssistantText() {
	}

	public static Component mode(String mode) {
		return Component.translatable("label.mineassist.mode." + mode);
	}

	public static Component model(String status) {
		return Component.translatable("label.mineassist.model." + status);
	}

	public static Component source(KnowledgeSourceDto source) {
		var title = Component.literal(source.title());
		try {
			URI uri = URI.create(source.source());
			// Only known documentation sites become clickable; never executable links.
			if ("https".equals(uri.getScheme()) && uri.getUserInfo() == null && uri.getHost() != null
				&& Set.of("minecraft.net", "www.minecraft.net", "education.minecraft.net", "minecraft.wiki", "ko.minecraft.wiki").contains(uri.getHost())
				&& (uri.getPort() == -1 || uri.getPort() == 443)) {
				title.withStyle(style -> style.withColor(ChatFormatting.AQUA).withUnderlined(true)
					.withClickEvent(new ClickEvent.OpenUrl(uri)));
			}
		} catch (IllegalArgumentException ignored) {
			// An invalid reference remains readable and cannot break answer display.
		}
		return title;
	}
}
