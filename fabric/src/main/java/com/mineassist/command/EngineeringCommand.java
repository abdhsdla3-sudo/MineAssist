package com.mineassist.command;

import static com.mojang.brigadier.arguments.StringArgumentType.getString;
import static com.mojang.brigadier.arguments.StringArgumentType.greedyString;

import com.mojang.brigadier.Command;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;

public final class EngineeringCommand {
	private EngineeringCommand() {
	}

	public static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("eng")
		.executes(context -> showUsage(context.getSource()))
		.then(Commands.argument("question", greedyString())
			.executes(context -> handle(
				context.getSource(),
				getString(context, "question")
			))));
	}

	private static int handle(CommandSourceStack source, String question) throws CommandSyntaxException {
		source.getPlayerOrException();

		source.sendSuccess(() -> Component.translatable("command.mineassist.engineering.header"), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.request.question", question), false);
		source.sendSuccess(() -> Component.translatable("command.mineassist.engineering.pending"), false);

		return Command.SINGLE_SUCCESS;
	}

	private static int showUsage(CommandSourceStack source) {
		source.sendFailure(Component.translatable("command.mineassist.engineering.usage"));
		return 0;
	}
}
