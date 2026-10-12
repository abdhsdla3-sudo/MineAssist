package com.mineassist.network;

import io.netty.buffer.Unpooled;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.network.RegistryFriendlyByteBuf;

public final class AssistantDisplayPayloadTest {
	private AssistantDisplayPayloadTest() {
	}

	public static void main(String[] args) {
		var payload = new AssistantDisplayPayload("minecraft:overworld", "engineering", "disabled", "호퍼 문제를 확인하세요.", List.of(new BlockPos(-100, 64, 200)));
		var buffer = new RegistryFriendlyByteBuf(Unpooled.buffer(), RegistryAccess.EMPTY);
		try {
			AssistantDisplayPayload.CODEC.encode(buffer, payload);
			if (!payload.equals(AssistantDisplayPayload.CODEC.decode(buffer))) {
				throw new AssertionError("Display payload round-trip failed");
			}
			buffer.clear();
			buffer.writeUtf("minecraft:overworld");
			buffer.writeUtf("engineering");
			buffer.writeUtf("disabled");
			buffer.writeUtf("테스트");
			buffer.writeVarInt(9);
			boolean rejected = false;
			try {
				AssistantDisplayPayload.CODEC.decode(buffer);
			} catch (IllegalArgumentException expected) {
				rejected = true;
			}
			if (!rejected) {
				throw new AssertionError("Oversized target count accepted");
			}
		} finally {
			buffer.release();
		}
	}
}
