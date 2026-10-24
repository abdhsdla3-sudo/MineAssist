package com.mineassist.client.screen;

import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.network.chat.Component;
import com.mineassist.client.MineAssistClient;
import com.mineassist.network.BackendProcessManager;
import java.util.Locale;
import org.lwjgl.glfw.GLFW;

public final class AssistantScreen extends Screen {
	private EditBox question;
	private Button send;
	private Button retry;
	private String draft = "";
	private int panelWidth;
	private int top;

	public AssistantScreen() {
		super(Component.translatable("screen.mineassist.title"));
	}

	@Override
	protected void init() {
		if (question != null) {
			draft = question.getValue();
		}
		panelWidth = Math.min(360, width - 32);
		top = Math.max(8, (height - 230) / 2);
		int left = (width - panelWidth) / 2;
		int half = (panelWidth - 8) / 2;
		question = addRenderableWidget(new EditBox(font, left, top + 28, panelWidth, 20, Component.translatable("screen.mineassist.question")));
		question.setMaxLength(500);
		question.setHint(Component.translatable("screen.mineassist.question"));
		question.setValue(draft);
		addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.mining"), button -> preset("screen.mineassist.preset.mining"))
			.bounds(left, top + 56, half, 20).build());
		addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.structure"), button -> preset("screen.mineassist.preset.structure"))
			.bounds(left + half + 8, top + 56, half, 20).build());
		send = addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.send"), button -> submit())
			.bounds(left, top + 84, half, 20).build());
		addRenderableWidget(Button.builder(Component.translatable("gui.back"), button -> onClose())
			.bounds(left + half + 8, top + 84, half, 20).build());
		addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.status"), button -> command("ai status"))
			.bounds(left, top + 112, half, 20).build());
		addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.cancel"), button -> command("ai cancel"))
			.bounds(left + half + 8, top + 112, half, 20).build());
		retry = addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.backend_retry"), button -> MineAssistClient.backendStartup().retry())
			.bounds(left, top + 140, half, 20).build());
		addRenderableWidget(Button.builder(Component.translatable("screen.mineassist.help"), button -> command("ai help"))
			.bounds(left + half + 8, top + 140, half, 20).build());
		question.setResponder(value -> send.active = !value.isBlank());
		send.active = !question.getValue().isBlank();
		setInitialFocus(question);
		tick();
	}

	@Override
	public void tick() {
		var state = MineAssistClient.backendStartup().state();
		retry.active = minecraft != null && minecraft.getSingleplayerServer() != null
			&& (state == BackendProcessManager.State.FAILED || state == BackendProcessManager.State.WAITING_SINGLEPLAYER || state == BackendProcessManager.State.DISABLED);
	}

	private void preset(String key) {
		question.setValue(Component.translatable(key).getString());
		setFocused(question);
	}

	private void submit() {
		String text = question.getValue().strip();
		if (!text.isEmpty()) {
			command("ai ask " + text);
		}
	}

	private void command(String command) {
		if (minecraft != null && minecraft.player != null && minecraft.getConnection() != null) {
			minecraft.getConnection().sendCommand(command);
			onClose();
		}
	}

	@Override
	public boolean keyPressed(KeyEvent event) {
		if (question != null && question.isFocused() && (event.key() == GLFW.GLFW_KEY_ENTER || event.key() == GLFW.GLFW_KEY_KP_ENTER)) {
			submit();
			return true;
		}
		return super.keyPressed(event);
	}

	@Override
	public boolean isPauseScreen() {
		return false;
	}

	@Override
	public void render(GuiGraphics graphics, int mouseX, int mouseY, float delta) {
		graphics.drawCenteredString(font, title, width / 2, top + 5, 0xFFFFD166);
		var startup = MineAssistClient.backendStartup();
		String key = startup.state() == BackendProcessManager.State.FAILED ? "failure." + startup.reason() : startup.state().name().toLowerCase(Locale.ROOT);
		graphics.drawWordWrap(font, Component.translatable("screen.mineassist.backend_state", Component.translatable("label.mineassist.startup." + key)), (width - panelWidth) / 2, top + 166, panelWidth, 0xFFFFD166);
		graphics.drawWordWrap(font, Component.translatable("screen.mineassist.note"), (width - panelWidth) / 2, top + 194, panelWidth, 0xFFDDDDDD);
		super.render(graphics, mouseX, mouseY, delta);
	}
}
