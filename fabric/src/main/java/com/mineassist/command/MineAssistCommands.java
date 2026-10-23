package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;

import com.mineassist.MineAssist;
import com.mineassist.context.PlayerContextCollector;
import com.mineassist.dto.EquipmentDto;
import com.mineassist.dto.ItemStackDto;
import com.mineassist.dto.PlayerContextDto;
import com.mojang.brigadier.Command;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.util.Locale;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class MineAssistCommands {
	private MineAssistCommands() {
	}

	public static void register() {
		CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) -> {
			dispatcher.register(Commands.literal("ai")
				.executes(context -> {
					context.getSource().sendFailure(Component.translatable("command.mineassist.ai.usage"));
					return 0;
				})
				.then(Commands.literal("status")
					.executes(context -> showStatus(context.getSource())))
				.then(Commands.literal("context")
					.executes(context -> showPlayerContext(context.getSource())))
				.then(Commands.literal("cancel")
					.executes(context -> BackendCommandSupport.cancelAnalysis(context.getSource())))
				.then(Commands.argument("question", greedyString())
					.executes(context -> BackendCommandSupport.routeQuestion(context.getSource(), getString(context, "question")))));
			BasicCommand.register(dispatcher);
			EngineeringCommand.register(dispatcher);
		});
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
		PlayerContextDto context = PlayerContextCollector.collect(source.getPlayerOrException());
		EquipmentDto equipment = context.equipment();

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
			formatItem(context.mainHand()),
			formatItem(context.offHand())
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.inventory",
			context.inventory().size(),
			net.minecraft.world.entity.player.Inventory.INVENTORY_SIZE
		), false);
		source.sendSuccess(() -> Component.translatable(
			"command.mineassist.context.equipment",
			formatItem(equipment.head()),
			formatItem(equipment.chest()),
			formatItem(equipment.legs()),
			formatItem(equipment.feet())
		), false);
		var supplies = context.supplies();
		source.sendSuccess(() -> Component.translatable("command.mineassist.context.supplies",
			supplies.consumableFoodCount(), supplies.usablePickaxeCount(), supplies.torchCount(),
			Component.translatable(supplies.hasLowDurabilityPickaxe() ? "command.mineassist.context.durability.low" : "command.mineassist.context.durability.not_low")), false);

		return Command.SINGLE_SUCCESS;
	}

	private static String formatItem(ItemStackDto item) {
		return item.isEmpty() ? "-" : item.id() + " x" + item.count();
	}

	private static String formatDecimal(double value) {
		return String.format(Locale.ROOT, "%.1f", value);
	}
}
