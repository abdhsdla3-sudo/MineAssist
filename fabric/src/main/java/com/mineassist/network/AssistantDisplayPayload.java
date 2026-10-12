package com.mineassist.network;

import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

public record AssistantDisplayPayload(String dimension, String mode, String llmStatus, String answer, List<BlockPos> targets)
	implements CustomPacketPayload {
	public static final Type<AssistantDisplayPayload> TYPE = new Type<>(ResourceLocation.fromNamespaceAndPath("mineassist", "assistant_display"));
	public static final StreamCodec<RegistryFriendlyByteBuf, AssistantDisplayPayload> CODEC = StreamCodec.of(
		AssistantDisplayPayload::encode, AssistantDisplayPayload::decode
	);

	public AssistantDisplayPayload {
		targets = targets.stream().map(BlockPos::immutable).toList();
		if (dimension == null || dimension.length() > 256 || answer == null || answer.length() > 4000
			|| !List.of("basic", "engineering").contains(mode)
			|| !List.of("disabled", "generated", "unavailable").contains(llmStatus) || targets.size() > 8) {
			throw new IllegalArgumentException("Invalid display payload");
		}
	}

	private static void encode(RegistryFriendlyByteBuf buffer, AssistantDisplayPayload payload) {
		buffer.writeUtf(payload.dimension, 256);
		buffer.writeUtf(payload.mode, 16);
		buffer.writeUtf(payload.llmStatus, 16);
		buffer.writeUtf(payload.answer, 4000);
		buffer.writeVarInt(payload.targets.size());
		payload.targets.forEach(buffer::writeBlockPos);
	}

	private static AssistantDisplayPayload decode(RegistryFriendlyByteBuf buffer) {
		String dimension = buffer.readUtf(256);
		String mode = buffer.readUtf(16);
		String llmStatus = buffer.readUtf(16);
		String answer = buffer.readUtf(4000);
		int count = buffer.readVarInt();
		if (count < 0 || count > 8) {
			throw new IllegalArgumentException("Too many display targets");
		}
		List<BlockPos> targets = new ArrayList<>(count);
		for (int index = 0; index < count; index++) {
			targets.add(buffer.readBlockPos());
		}
		return new AssistantDisplayPayload(dimension, mode, llmStatus, answer, targets);
	}

	@Override
	public Type<? extends CustomPacketPayload> type() {
		return TYPE;
	}
}
