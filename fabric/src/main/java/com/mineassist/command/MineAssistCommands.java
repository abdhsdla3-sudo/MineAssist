package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;
import static com.mojang.brigadier.arguments.IntegerArgumentType.getInteger;
import static com.mojang.brigadier.arguments.IntegerArgumentType.integer;

import com.mineassist.MineAssist;
import com.mineassist.context.PlayerContextCollector;
import com.mineassist.dto.PlayerContextDto;
import com.mineassist.ui.ItemDisplay;
import com.mojang.brigadier.Command;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.util.Locale;
import java.util.ArrayList;
import java.util.List;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.player.Inventory;

public final class MineAssistCommands {
	private MineAssistCommands() {
	}

	public static void register() {
		RedstoneLessonCommand.initialize();
		CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) -> {
			dispatcher.register(Commands.literal("ai")
				.executes(context -> {
					context.getSource().sendFailure(Component.translatable("command.mineassist.ai.usage"));
					return 0;
				})
				.then(Commands.literal("status")
					.executes(context -> showStatus(context.getSource())))
				.then(Commands.literal("controls")
					.executes(context -> com.mineassist.ui.ControlHelp.show(context.getSource())))
				.then(Commands.literal("context")
					.executes(context -> showPlayerContext(context.getSource()))
					.then(Commands.literal("inventory")
						.executes(context -> showInventory(context.getSource(), 1))
						.then(Commands.argument("page", integer(1, 5))
							.executes(context -> showInventory(context.getSource(), getInteger(context, "page"))))))
				.then(Commands.literal("help")
					.executes(context -> showHelp(context.getSource(), false))
					.then(Commands.literal("dev").executes(context -> showHelp(context.getSource(), true))))
				.then(Commands.literal("ask")
					.then(Commands.argument("question", greedyString())
						.executes(context -> BackendCommandSupport.routeQuestion(context.getSource(), getString(context, "question")))))
				.then(Commands.literal("cancel")
					.executes(context -> BackendCommandSupport.cancelAnalysis(context.getSource())))
				.then(Commands.literal("build")
					.executes(context -> {
						context.getSource().sendSuccess(() -> Component.translatable("command.mineassist.build.usage"), false);
						return Command.SINGLE_SUCCESS;
					})
					.then(Commands.literal("list").executes(context -> BackendCommandSupport.showBuildCatalog(context.getSource()))))
				.then(Commands.argument("question", greedyString())
					.executes(context -> routeQuestion(context.getSource(), getString(context, "question")))));
			BasicCommand.register(dispatcher);
			EngineeringCommand.register(dispatcher);
			RedstoneLessonCommand.register(dispatcher);
		});
	}

	private static int routeQuestion(net.minecraft.commands.CommandSourceStack source, String question)
		throws CommandSyntaxException {
		// Brigadier may fall back to the greedy argument when a literal has invalid children.
		String first = question.split("\\s+", 2)[0];
		if (List.of("help", "context", "status", "controls", "cancel", "ask", "build", "logic").contains(first)) {
			source.sendFailure(Component.translatable("command.mineassist.ai.usage"));
			return 0;
		}
		return BackendCommandSupport.routeQuestion(source, question);
	}

	private static int showHelp(net.minecraft.commands.CommandSourceStack source, boolean developer) {
		source.sendSuccess(() -> Component.translatable("command.mineassist.help.header"), false);
		if (developer) {
			for (String key : List.of("basic", "engineering", "metrics")) {
				source.sendSuccess(() -> Component.translatable("command.mineassist.help.dev." + key), false);
			}
		} else {
			for (String key : List.of("question", "status", "context", "controls", "cancel", "logic", "developer")) {
				source.sendSuccess(() -> Component.translatable("command.mineassist.help." + key), false);
			}
			source.sendSuccess(() -> Component.translatable("command.mineassist.help.window", Component.keybind("key.mineassist.open")), false);
		}
		return Command.SINGLE_SUCCESS;
	}

	private static int showStatus(net.minecraft.commands.CommandSourceStack source) {
		String modVersion = FabricLoader.getInstance()
			.getModContainer(MineAssist.MOD_ID)
			.map(container -> container.getMetadata().getVersion().getFriendlyString())
			.orElse("unknown");

		source.sendSuccess(() -> Component.translatable("command.mineassist.status.header"), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.status.mod_version", modVersion), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.status.minecraft_version",
			MineAssist.TARGET_MINECRAFT_VERSION
		), false);
		BackendCommandSupport.checkHealth(source);

		return Command.SINGLE_SUCCESS;
	}

	private static int showPlayerContext(net.minecraft.commands.CommandSourceStack source)
		throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		PlayerContextDto context = PlayerContextCollector.collect(player);

		source.sendSuccess(() -> Component.translatable("command.mineassist.context.header"), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.position",
			formatDecimal(context.x()),
			formatDecimal(context.y()),
			formatDecimal(context.z()),
			context.dimension()
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.health",
			formatDecimal(context.health()),
			formatDecimal(context.maxHealth())
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.hunger",
			context.hunger(),
			formatDecimal(context.saturation())
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.hands",
			ItemDisplay.format(player.getMainHandItem()),
			ItemDisplay.format(player.getOffhandItem())
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.inventory",
			context.inventory().size(),
			net.minecraft.world.entity.player.Inventory.INVENTORY_SIZE
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.equipment",
			ItemDisplay.format(player.getItemBySlot(EquipmentSlot.HEAD)),
			ItemDisplay.format(player.getItemBySlot(EquipmentSlot.CHEST)),
			ItemDisplay.format(player.getItemBySlot(EquipmentSlot.LEGS)),
			ItemDisplay.format(player.getItemBySlot(EquipmentSlot.FEET))
		), false);
		var supplies = context.supplies();
		source.sendSuccess(() -> Component.translatable("command.mineassist.context.supplies",
			supplies.consumableFoodCount(), supplies.usablePickaxeCount(), supplies.torchCount(),
			Component.translatable(supplies.hasLowDurabilityPickaxe() ? "command.mineassist.context.durability.low" : "command.mineassist.context.durability.not_low")), false);

		return Command.SINGLE_SUCCESS;
	}

	private static int showInventory(net.minecraft.commands.CommandSourceStack source, int page)
		throws CommandSyntaxException {
		var inventory = source.getPlayerOrException().getInventory();
		List<Integer> occupied = new ArrayList<>();
		for (int slot = 0; slot < Inventory.INVENTORY_SIZE; slot++) {
			if (!inventory.getItem(slot).isEmpty()) {
				occupied.add(slot);
			}
		}
		int pages = Math.max(1, (occupied.size() + 7) / 8);
		if (page > pages) {
			source.sendFailure(Component.translatable("command.mineassist.context.page_invalid", pages));
			return 0;
		}
		source.sendSuccess(() -> Component.translatable("command.mineassist.context.page", page, pages), false);
		if (occupied.isEmpty()) {
			source.sendSuccess(() -> Component.translatable("command.mineassist.context.empty"), false);
		}
		for (int index = (page - 1) * 8; index < Math.min(page * 8, occupied.size()); index++) {
			int slot = occupied.get(index);
			Component line = Component.translatable("command.mineassist.context.slot", slot + 1, ItemDisplay.format(inventory.getItem(slot)));
			source.sendSuccess(() -> line, false);
		}
		return Command.SINGLE_SUCCESS;
	}

	private static String formatDecimal(double value) {
		return String.format(Locale.ROOT, "%.1f", value);
	}
}
