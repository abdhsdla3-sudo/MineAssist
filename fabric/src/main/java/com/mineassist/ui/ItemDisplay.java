package com.mineassist.ui;

import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.contents.TranslatableContents;
import net.minecraft.world.item.ItemStack;

/** Keeps native translation components intact until the receiving client renders them. */
public final class ItemDisplay {
	private ItemDisplay() {
	}

	public static Component format(ItemStack stack) {
		if (stack.isEmpty()) {
			return Component.translatable("command.mineassist.context.empty");
		}
		Component name = safeName(stack.getItemName(), 0);
		Component custom = stack.get(DataComponents.CUSTOM_NAME);
		if (custom != null) {
			// Flatten only the untrusted custom label, discarding click/hover/style events.
			String label = clip(custom.getString());
			name = Component.translatable("command.mineassist.context.custom_name", Component.literal(label), name);
		}
		return Component.translatable("command.mineassist.context.item", name, stack.getCount());
	}

	private static Component safeName(Component name, int depth) {
		if (depth >= 16) { return Component.literal("…"); }
		if (name.getContents() instanceof TranslatableContents translation) {
			Object[] args = java.util.Arrays.copyOf(translation.getArgs(), Math.min(16, translation.getArgs().length));
			for (int index = 0; index < args.length; index++) {
				if (args[index] instanceof Component component) { args[index] = safeName(component, depth + 1); }
			}
			var clean = translation.getFallback() == null ? Component.translatable(translation.getKey(), args)
				: Component.translatableWithFallback(translation.getKey(), translation.getFallback(), args);
			name.getSiblings().stream().limit(16).forEach(sibling -> clean.append(safeName(sibling, depth + 1)));
			return clean;
		}
		return Component.literal(clip(name.getString()));
	}

	private static String clip(String label) {
		return label.codePointCount(0, label.length()) > 80 ? label.substring(0, label.offsetByCodePoints(0, 80)) + "…" : label;
	}
}
