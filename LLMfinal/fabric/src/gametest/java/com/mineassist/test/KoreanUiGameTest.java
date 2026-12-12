package com.mineassist.test;

import com.mineassist.client.screen.AssistantScreen;
import com.mojang.blaze3d.platform.InputConstants;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.gui.components.EditBox;
import org.lwjgl.glfw.GLFW;

final class KoreanUiGameTest {
    static void run(ClientGameTestContext context) {
        if (!FabricLoader.getInstance().isModLoaded("koreanpatch")) throw new AssertionError("Korean input mod must actually load");
        try (var singleplayer = context.worldBuilder().create()) {
            context.runOnClient(client -> {
                client.gui.getChat().clearMessages(true);
                client.options.keyInventory.setKey(InputConstants.Type.KEYSYM.getOrCreate(GLFW.GLFW_KEY_R));
                KeyMapping.resetMapping();
            });
            try {
                singleplayer.getServer().runOnServer(server -> {
                    var source = server.getPlayerList().getPlayers().getFirst().createCommandSourceStack();
                    server.getCommands().performPrefixedCommand(source, "ai 조작키 알려줘");
                });
                context.waitFor(client -> MineAssistClientGameTest.chatMessages(client).stream()
                    .anyMatch(message -> message.content().getString().contains("인벤토리 열기 R")), 600);
                context.runOnClient(client -> {
                    var messages = MineAssistClientGameTest.chatMessages(client);
                    if (messages.stream().noneMatch(message -> message.content().getString().contains("아이템 버리기 Q")
                        && message.content().getString().contains("보조 손 교체 F"))) throw new AssertionError("Wrong control action");
                    KeyMapping.click(InputConstants.Type.KEYSYM.getOrCreate(GLFW.GLFW_KEY_K));
                });
                context.waitFor(client -> client.screen instanceof AssistantScreen, 600);
                context.runOnClient(client -> {
                    var field = client.screen.children().stream().filter(EditBox.class::isInstance).map(EditBox.class::cast).findFirst().orElseThrow();
                    field.setValue("지금 무엇을 하면 좋을까요?");
                    if (!field.getValue().equals("지금 무엇을 하면 좋을까요?")) throw new AssertionError("Korean text lost");
                });
                context.takeScreenshot("mineassist-korean-controls-input");
            } finally {
                context.runOnClient(client -> {
                    client.setScreen(null);
                    client.options.keyInventory.setKey(InputConstants.Type.KEYSYM.getOrCreate(GLFW.GLFW_KEY_E));
                    KeyMapping.resetMapping();
                });
            }
        }
    }
}
