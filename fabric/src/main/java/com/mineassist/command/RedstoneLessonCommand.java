package com.mineassist.command;

import com.mineassist.context.PlayerContextCollector;
import com.mineassist.context.StructureContextCollector;
import com.mineassist.context.WorldStructureScanner;
import com.mineassist.dto.AiRequestDto;
import com.mineassist.dto.BlockPositionDto;
import com.mineassist.dto.RedstoneLessonDto;
import com.mineassist.dto.StructureBlockDto;
import com.mineassist.network.RequestMetrics;
import com.mineassist.serialization.MineAssistJson;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;
import java.util.stream.Collectors;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;

/** Bounded, read-only truth-table lessons. All state is owned by the server thread. */
public final class RedstoneLessonCommand {
	private static final Map<UUID, Lesson> LESSONS = new HashMap<>();
	private static final Set<String> DYNAMIC_PROPERTIES = Set.of("power", "powered", "lit", "locked");
	private static final class Lesson {
		final ServerPlayer player;
		final ResourceKey<Level> dimension;
		final String goal;
		final Map<Integer, RedstoneLessonDto.Observation> observations = new TreeMap<>();
		BlockPos a;
		BlockPos b;
		BlockPos output;
		String revision;
		long pendingUntil;
		RedstoneLessonDto.Observation pending;
		Lesson(ServerPlayer player, String goal) {
			this.player = player;
			this.dimension = player.level().dimension();
			this.goal = goal;
		}
	}
	private RedstoneLessonCommand() { }

	public static void initialize() {
		ServerPlayConnectionEvents.DISCONNECT.register((handler, server) -> LESSONS.remove(handler.player.getUUID()));
		ServerLifecycleEvents.SERVER_STOPPED.register(server -> LESSONS.clear());
		ServerTickEvents.END_SERVER_TICK.register(server -> {
			for (var iterator = LESSONS.values().iterator(); iterator.hasNext();) {
				Lesson lesson = iterator.next();
				if (!lesson.player.level().dimension().equals(lesson.dimension)) { iterator.remove(); continue; }
				if (lesson.pending == null || lesson.player.level().getGameTime() < lesson.pendingUntil - 10) { continue; }
				try {
					validate(lesson);
					if (!lesson.pending.equals(observe(lesson))) { throw new IllegalArgumentException("측정 중 입력이나 출력이 바뀌었습니다. 신호가 안정된 뒤 다시 sample을 실행하세요."); }
					if (lesson.player.level().getGameTime() < lesson.pendingUntil) { continue; }
					if (!revision(lesson).equals(lesson.revision)) { throw new IllegalArgumentException("측정 중 배선이 바뀌었습니다. sample을 다시 실행하세요."); }
					int key = (lesson.pending.a() ? 2 : 0) + (lesson.pending.b() ? 1 : 0);
					var previous = lesson.observations.get(key);
					if (previous != null && previous.output() != lesson.pending.output()) {
						lesson.observations.clear();
						throw new IllegalArgumentException("같은 입력에서 출력이 달라져 기록을 지웠습니다. 지연·클록·다른 입력을 확인하고 다시 측정하세요.");
					}
					lesson.observations.put(key, lesson.pending);
					say(lesson.player, "측정 완료 A=" + bit(lesson.pending.a()) + " B=" + bit(lesson.pending.b())
						+ " 출력=" + bit(lesson.pending.output()) + " · " + lesson.observations.size() + "/" + (lesson.goal.equals("NOT") ? 2 : 4) + " 조합. /ai logic explain으로 분석하세요.");
					lesson.pending = null;
				} catch (IllegalArgumentException error) { lesson.pending = null; say(lesson.player, error.getMessage()); }
			}
		});
	}

	public static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		var command = Commands.literal("logic").executes(context -> help(context.getSource()));
		command.then(Commands.literal("goal").then(Commands.argument("description", com.mojang.brigadier.arguments.StringArgumentType.greedyString())
			.executes(context -> BackendCommandSupport.inferLogicGoal(context.getSource(),
				com.mojang.brigadier.arguments.StringArgumentType.getString(context, "description")))));
		for (String goal : List.of("and", "or", "not")) {
			command.then(Commands.literal(goal).executes(context -> {
				var player = context.getSource().getPlayerOrException();
				BackendCommandSupport.cancelRequest(context.getSource());
				LESSONS.put(player.getUUID(), new Lesson(player, goal.toUpperCase(java.util.Locale.ROOT)));
				say(player, "목표 " + goal.toUpperCase(java.util.Locale.ROOT) + " 확인. 레버를 보고 /ai logic a" + (goal.equals("not") ? "" : ", 다른 레버를 보고 /ai logic b") + ", 램프를 보고 /ai logic output을 실행하세요.");
				return 1;
			}));
		}
		for (String action : List.of("a", "b", "output", "sample", "reset", "explain")) {
			command.then(Commands.literal(action).executes(context -> act(context.getSource(), action)));
		}
		dispatcher.register(Commands.literal("ai").then(command));
	}

	private static int help(CommandSourceStack source) {
		source.sendSuccess(() -> Component.literal("자연어 목표 해석 /ai logic goal 두 레버 중 하나만 켜도 램프가 켜지게 하고 싶어. AI 해석을 확인한 뒤 목표를 선택하세요."), false);
		source.sendSuccess(() -> Component.literal("[레드스톤 학습] /ai logic and|or|not → 레버 지정 a/b → 램프 지정 output → 각 입력 조합에서 sample → explain. 배선을 고치면 다시 모든 조합을 측정하세요. 블록은 직접 조작합니다."), false);
		var goals = Component.literal("원하는 동작 선택 ");
		for (String goal : List.of("not", "and", "or")) {
			goals.append(Component.literal("[" + goal.toUpperCase(java.util.Locale.ROOT) + "] ").withStyle(style -> style
				.withColor(net.minecraft.ChatFormatting.AQUA).withClickEvent(new net.minecraft.network.chat.ClickEvent.RunCommand("/ai logic " + goal))));
		}
		source.sendSuccess(() -> goals, false);
		var actions = Component.literal("대상을 바라본 뒤 클릭 ");
		for (String action : List.of("a", "b", "output", "sample", "explain", "reset")) {
			actions.append(Component.literal("[" + action + "] ").withStyle(style -> style
				.withColor(net.minecraft.ChatFormatting.YELLOW).withClickEvent(new net.minecraft.network.chat.ClickEvent.RunCommand("/ai logic " + action))));
		}
		source.sendSuccess(() -> actions, false);
		return 1;
	}

	private static int act(CommandSourceStack source, String action) throws CommandSyntaxException {
		var player = source.getPlayerOrException();
		if (!action.equals("explain")) { BackendCommandSupport.cancelRequest(source); }
		try {
			Lesson lesson = LESSONS.get(player.getUUID());
			if (lesson == null || lesson.player != player || !lesson.dimension.equals(player.level().dimension())) {
				throw new IllegalArgumentException("먼저 /ai logic and 또는 or 또는 not으로 원하는 동작을 정하세요.");
			}
			if (Set.of("a", "b", "output").contains(action)) {
				BlockPos position = WorldStructureScanner.lookedAt(player);
				if (!player.level().getBlockState(position).is(action.equals("output") ? Blocks.REDSTONE_LAMP : Blocks.LEVER)) {
					throw new IllegalArgumentException(action.equals("output") ? "출력은 레드스톤 램프를 바라보고 지정하세요." : "입력은 레버를 바라보고 지정하세요.");
				}
				if (action.equals("b") && lesson.goal.equals("NOT")) { throw new IllegalArgumentException("NOT은 입력 A 하나를 사용합니다."); }
				if (action.equals("a")) { lesson.a = position; }
				if (action.equals("b")) { lesson.b = position; }
				if (action.equals("output")) { lesson.output = position; }
				clear(lesson);
				say(player, action + " 지정 " + position.toShortString() + ". 지정 변경으로 이전 기록을 지웠습니다.");
				return 1;
			}
			if (action.equals("reset")) { clear(lesson); say(player, "관측 기록을 지웠습니다. 입력·출력 지정은 유지합니다."); return 1; }
			validate(lesson);
			if (lesson.pending != null) { throw new IllegalArgumentException("약 1초 동안 측정 중입니다. 입력과 배선을 유지하세요."); }
			String current = revision(lesson);
			if (!current.equals(lesson.revision)) {
				BackendCommandSupport.cancelRequest(source);
				clear(lesson);
				lesson.revision = current;
				say(player, "현재 배선으로 새 관측을 시작합니다. 모든 입력 조합을 다시 측정하세요.");
			}
			if (action.equals("sample")) {
				lesson.pending = observe(lesson);
				lesson.pendingUntil = player.level().getGameTime() + 20;
				say(player, "20게임 틱 동안 입력·출력을 확인합니다. 레버와 배선을 유지하세요.");
				return 1;
			}
			return explain(source, lesson);
		} catch (IllegalArgumentException error) { source.sendFailure(Component.literal(error.getMessage())); return 0; }
	}

	private static void clear(Lesson lesson) { lesson.observations.clear(); lesson.pending = null; lesson.revision = null; }
	private static void say(ServerPlayer player, String message) { player.sendSystemMessage(Component.literal("[MineAssist] " + message)); }
	private static int bit(boolean value) { return value ? 1 : 0; }
	private static BlockPositionDto position(BlockPos position) { return position == null ? null : new BlockPositionDto(position.getX(), position.getY(), position.getZ()); }

	private static void validate(Lesson lesson) {
		if (lesson.a == null || lesson.output == null || (!lesson.goal.equals("NOT") && lesson.b == null)) { throw new IllegalArgumentException("입력 A와 출력 램프를 지정하세요. AND·OR에는 입력 B도 필요합니다."); }
		if (lesson.a.equals(lesson.b)) { throw new IllegalArgumentException("입력 A와 B는 서로 다른 레버를 지정하세요."); }
		for (BlockPos position : new BlockPos[] { lesson.a, lesson.b == null ? lesson.a : lesson.b, lesson.output }) {
			if (!lesson.player.level().hasChunk(SectionPos.blockToSectionCoord(position.getX()), SectionPos.blockToSectionCoord(position.getZ()))
				|| Math.abs(position.getX() - lesson.output.getX()) > 6 || Math.abs(position.getY() - lesson.output.getY()) > 6 || Math.abs(position.getZ() - lesson.output.getZ()) > 6
				|| lesson.player.distanceToSqr(position.getX() + 0.5, position.getY() + 0.5, position.getZ() + 0.5) > 144) {
				throw new IllegalArgumentException("출력 반경 6블록의 작은 회로에서, 대상들로부터 12블록 이내에 서서 검사하세요.");
			}
			if (!lesson.player.level().getBlockState(position).is(position.equals(lesson.output) ? Blocks.REDSTONE_LAMP : Blocks.LEVER)) {
				throw new IllegalArgumentException("지정한 레버나 램프가 바뀌었습니다. 다시 지정하세요.");
			}
		}
	}

	private static RedstoneLessonDto.Observation observe(Lesson lesson) {
		return new RedstoneLessonDto.Observation(lesson.player.level().getBlockState(lesson.a).getValue(BlockStateProperties.POWERED),
			lesson.b != null && lesson.player.level().getBlockState(lesson.b).getValue(BlockStateProperties.POWERED),
			lesson.player.level().getBlockState(lesson.output).getValue(BlockStateProperties.LIT));
	}

	private static String revision(Lesson lesson) {
		StringBuilder text = new StringBuilder();
		for (BlockPos position : BlockPos.betweenClosed(lesson.output.offset(-6, -6, -6), lesson.output.offset(6, 6, 6))) {
			if (!lesson.player.level().isInWorldBounds(position) || !lesson.player.level().hasChunk(SectionPos.blockToSectionCoord(position.getX()), SectionPos.blockToSectionCoord(position.getZ()))) {
				throw new IllegalArgumentException("관측 범위를 읽을 수 없습니다. 월드 경계에서 떨어진 회로로 다시 시도하세요.");
			}
			var state = lesson.player.level().getBlockState(position);
			text.append(BuiltInRegistries.BLOCK.getKey(state.getBlock()));
			state.getValues().entrySet().stream().filter(entry -> !DYNAMIC_PROPERTIES.contains(entry.getKey().getName()))
				.sorted(java.util.Comparator.comparing(entry -> entry.getKey().getName()))
				.forEach(entry -> text.append(entry.getKey().getName()).append('=').append(entry.getValue()).append(';'));
			text.append('|');
		}
		try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(text.toString().getBytes(StandardCharsets.UTF_8))); }
		catch (java.security.NoSuchAlgorithmException error) { throw new IllegalStateException(error); }
	}

	private static int explain(CommandSourceStack source, Lesson lesson) {
		var scan = WorldStructureScanner.scanAt(lesson.player.level(), lesson.output);
		if (scan.omittedBlocks() > 0 || scan.skippedBlocks() > 0) { throw new IllegalArgumentException("회로가 너무 크거나 일부 영역이 제외됐습니다. 출력 주변의 지원 부품을 64개 이하로 줄이세요."); }
		var structure = StructureContextCollector.collect(lesson.player.level(), scan);
		var probes = com.mineassist.context.RedstoneProbeCollector.collect(lesson.player.level(), scan.structureBlocks(), lesson.output);
		var dto = new RedstoneLessonDto(lesson.goal, position(lesson.a), position(lesson.b), position(lesson.output), List.copyOf(lesson.observations.values()), probes);
		String question = "레드스톤 목표 " + lesson.goal + ". 관측한 진리표와 현재 부품을 근거로 동작 원리, 목표와 다른 이유, 수정 후보와 재검증 방법을 초보자에게 설명해 줘.";
		if (!BackendCommandSupport.beginRequest(source, question)) { return 0; }
		var request = AiRequestDto.redstone(question, PlayerContextCollector.collect(lesson.player), structure, dto);
		BackendCommandSupport.sendAssistant(source, MineAssistJson.serialize(request), "engineering",
			structure.structureBlocks().stream().map(StructureBlockDto::position).collect(Collectors.toUnmodifiableSet()),
			new RequestMetrics(0, 0, scan.elapsedNanos() / 1_000_000.0, scan.scannedBlocks(), structure.structureBlocks().size(), scan.skippedBlocks()));
		return 1;
	}
}
