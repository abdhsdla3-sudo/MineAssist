package com.mineassist.network;

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import java.util.zip.ZipInputStream;

public final class BackendProcessManagerTest {
	public static void main(String[] args) throws Exception {
		Path temporary = Files.createTempDirectory("MineAssist 설치 검증 ");
		try {
			Path install = temporary.resolve("bundle");
			try (var zip = new ZipInputStream(Files.newInputStream(Path.of(args[0])))) {
				for (var entry = zip.getNextEntry(); entry != null; entry = zip.getNextEntry()) {
					Path target = install.resolve(entry.getName()).normalize();
					if (!target.startsWith(install)) { throw new AssertionError("Unsafe archive"); }
					Files.createDirectories(target.getParent());
					Files.copy(zip, target);
				}
			}
			Path bundle = install.resolve(BackendProcessManager.bundledBackendVersion());
			BackendProcessManager.validateBundle(bundle);
			Path code = bundle.resolve("backend/mineassist_backend/server.py");
			String original = Files.readString(code, StandardCharsets.UTF_8);
			Files.writeString(code, original + "\n# changed\n", StandardCharsets.UTF_8);
			expectRejected(bundle);
			Files.writeString(code, original, StandardCharsets.UTF_8);
			BackendProcessManager.validateBundle(bundle);
			Path manifest = bundle.resolve("manifest.json");
			String metadata = Files.readString(manifest, StandardCharsets.UTF_8);
			Files.writeString(manifest, metadata.replace("\"apiVersion\": 1", "\"apiVersion\": 2"), StandardCharsets.UTF_8);
			expectRejected(bundle);
			Files.writeString(manifest, metadata, StandardCharsets.UTF_8);
			Files.delete(code);
			expectRejected(bundle);
			Files.writeString(code, original, StandardCharsets.UTF_8);
			checkLaunchFailuresAndRace(temporary.resolve("startup"), bundle);

			HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
			server.createContext("/health", exchange -> {
				byte[] body = "{\"status\":\"ok\",\"service\":\"mineassist-backend\",\"version\":\"0.19.2\",\"apiVersion\":1}".getBytes(StandardCharsets.UTF_8);
				exchange.getResponseHeaders().set("Content-Type", "application/json");
				exchange.sendResponseHeaders(200, body.length);
				try (var output = exchange.getResponseBody()) { output.write(body); }
			});
			server.start();
			BackendClient client = new BackendClient("http://127.0.0.1:" + server.getAddress().getPort());
			try {
				try (var manager = new BackendProcessManager(temporary.resolve("reuse"), client)) {
					manager.setSingleplayer(true);
					await(() -> manager.state() == BackendProcessManager.State.READY_REUSED);
					if (Files.exists(temporary.resolve("reuse"))) { throw new AssertionError("Reusing a manual Backend must not install or create process files"); }
					manager.setSingleplayer(false);
				}
				client.health().get(4, TimeUnit.SECONDS);
			} finally { server.stop(0); }
			checkSharedLeases(temporary.resolve("shared"));

			BackendClient unavailable = new BackendClient("http://127.0.0.1:" + server.getAddress().getPort());
			try (var manager = new BackendProcessManager(temporary.resolve("missing"), unavailable)) {
				await(() -> manager.state() == BackendProcessManager.State.WAITING_SINGLEPLAYER);
				if (Files.exists(temporary.resolve("missing"))) { throw new AssertionError("Title/multiplayer probe must not spawn or install"); }
				manager.setSingleplayer(true);
				await(() -> manager.state() == BackendProcessManager.State.FAILED);
				if (!manager.reason().equals("missing_bundle")) { throw new AssertionError("Missing bundle must be explained"); }
			}
			Path disabled = temporary.resolve("disabled");
			Files.createDirectories(disabled.resolve("config"));
			Files.writeString(disabled.resolve("config/mineassist.json"), "{\"autoStartBackend\":false}", StandardCharsets.UTF_8);
			try (var manager = new BackendProcessManager(disabled, unavailable)) {
				manager.setSingleplayer(true);
				await(() -> manager.state() == BackendProcessManager.State.DISABLED);
			}
		} finally {
			try (var paths = Files.walk(temporary)) {
				for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) { Files.deleteIfExists(path); }
			}
		}
	}

	private static void checkSharedLeases(Path directory) throws Exception {
		String instance = java.util.UUID.randomUUID().toString();
		var clients = java.util.concurrent.ConcurrentHashMap.<String>newKeySet();
		HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		server.createContext("/health", exchange -> {
			byte[] body = ("{\"status\":\"ok\",\"service\":\"mineassist-backend\",\"version\":\"0.19.2\",\"apiVersion\":1,"
				+ "\"managed\":{\"instanceId\":\"" + instance + "\",\"leaseProtocolVersion\":1}}").getBytes(StandardCharsets.UTF_8);
			exchange.getResponseHeaders().set("Content-Type", "application/json");
			exchange.sendResponseHeaders(200, body.length);
			try (var output = exchange.getResponseBody()) { output.write(body); }
		});
		server.createContext("/managed/lease", exchange -> {
			var body = com.google.gson.JsonParser.parseString(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8)).getAsJsonObject();
			if (!body.get("instanceId").getAsString().equals(instance)) { throw new AssertionError("Lease must target the probed instance"); }
			if (body.get("action").getAsString().equals("renew")) { clients.add(body.get("clientId").getAsString()); }
			else { clients.remove(body.get("clientId").getAsString()); }
			byte[] result = "{\"status\":\"ok\"}".getBytes(StandardCharsets.UTF_8);
			exchange.getResponseHeaders().set("Content-Type", "application/json");
			exchange.sendResponseHeaders(200, result.length);
			try (var output = exchange.getResponseBody()) { output.write(result); }
		});
		server.start();
		var client = new BackendClient("http://127.0.0.1:" + server.getAddress().getPort());
		var first = new BackendProcessManager(directory.resolve("first"), client);
		var second = new BackendProcessManager(directory.resolve("second"), client);
		try {
			first.setSingleplayer(true);
			second.setSingleplayer(true);
			await(() -> clients.size() == 2);
			first.close();
			await(() -> clients.size() == 1);
			client.health().get(4, TimeUnit.SECONDS);
			second.close();
			await(clients::isEmpty);
		} finally {
			first.close();
			second.close();
			server.stop(0);
		}
	}

	private static void checkLaunchFailuresAndRace(Path directory, Path bundle) throws Exception {
		Files.createDirectories(directory.resolve("config"));
		var config = new com.google.gson.JsonObject();
		config.addProperty("backendDirectory", bundle.toString());
		Files.writeString(directory.resolve("config/mineassist.json"), config.toString(), StandardCharsets.UTF_8);
		var instance = new java.util.concurrent.atomic.AtomicReference<String>();
		HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		server.createContext("/health", exchange -> {
			String body = instance.get() == null ? "{\"status\":\"ok\",\"service\":\"another-service\",\"version\":\"1\",\"apiVersion\":1}"
				: "{\"status\":\"ok\",\"service\":\"mineassist-backend\",\"version\":\"0.19.2\",\"apiVersion\":1,\"managed\":{\"instanceId\":\"" + instance.get() + "\",\"leaseProtocolVersion\":1}}";
			byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
			exchange.getResponseHeaders().set("Content-Type", "application/json");
			exchange.sendResponseHeaders(200, bytes.length);
			try (var output = exchange.getResponseBody()) { output.write(bytes); }
		});
		server.createContext("/managed/lease", exchange -> {
			exchange.getRequestBody().readAllBytes();
			byte[] body = "{\"status\":\"ok\"}".getBytes(StandardCharsets.UTF_8);
			exchange.getResponseHeaders().set("Content-Type", "application/json");
			exchange.sendResponseHeaders(200, body.length);
			try (var output = exchange.getResponseBody()) { output.write(body); }
		});
		server.start();
		var client = new BackendClient("http://127.0.0.1:" + server.getAddress().getPort());
		try {
			try (var manager = new BackendProcessManager(directory, client, builder -> { throw new IOException("Simulated missing py launcher"); })) {
				manager.setSingleplayer(true);
				await(() -> manager.state() == BackendProcessManager.State.FAILED);
				if (!manager.reason().equals("python")) { throw new AssertionError("Missing Python must have its own startup reason"); }
			}
			try (var manager = new BackendProcessManager(directory, client, builder -> new FakeProcess(false))) {
				manager.setSingleplayer(true);
				await(() -> manager.state() == BackendProcessManager.State.FAILED);
				if (!manager.reason().equals("process")) { throw new AssertionError("Port/process failure must not be treated as ready"); }
			}
			var starts = new java.util.concurrent.atomic.AtomicInteger();
			config.addProperty("ollamaModel", "saved-model:latest");
			Files.writeString(directory.resolve("config/mineassist.json"), config.toString(), StandardCharsets.UTF_8);
			var process = new FakeProcess(true);
			BackendProcessManager.ProcessLauncher launcher = builder -> {
				if (!"ollama".equals(builder.environment().get("MINEASSIST_LLM_PROVIDER"))
					|| !"saved-model:latest".equals(builder.environment().get("MINEASSIST_LLM_MODEL"))
					|| !"http://127.0.0.1:11434".equals(builder.environment().get("MINEASSIST_LLM_URL"))) {
					throw new AssertionError("Saved AI setup must reach the Backend without user environment variables");
				}
				starts.incrementAndGet();
				instance.set(builder.command().getLast());
				return process;
			};
			try (var first = new BackendProcessManager(directory, client, launcher);
				var second = new BackendProcessManager(directory, client, launcher)) {
				first.setSingleplayer(true);
				second.setSingleplayer(true);
				await(() -> ready(first) && ready(second));
				if (starts.get() != 1) { throw new AssertionError("Shared game directory must acquire one startup lock and re-probe before spawning"); }
			}
			if (process.destroyed) { throw new AssertionError("Closing managers must not kill a potentially shared child"); }
		} finally { server.stop(0); }
	}

	private static boolean ready(BackendProcessManager manager) {
		return manager.state() == BackendProcessManager.State.READY_OWNED || manager.state() == BackendProcessManager.State.READY_REUSED;
	}

	private static final class FakeProcess extends Process {
		private boolean alive;
		boolean destroyed;
		FakeProcess(boolean alive) { this.alive = alive; }
		@Override public java.io.OutputStream getOutputStream() { return java.io.OutputStream.nullOutputStream(); }
		@Override public java.io.InputStream getInputStream() { return java.io.InputStream.nullInputStream(); }
		@Override public java.io.InputStream getErrorStream() { return java.io.InputStream.nullInputStream(); }
		@Override public int waitFor() { return 0; }
		@Override public int exitValue() { if (alive) { throw new IllegalThreadStateException(); } return 0; }
		@Override public boolean isAlive() { return alive; }
		@Override public void destroy() { destroyed = true; alive = false; }
	}

	private static void expectRejected(Path bundle) throws Exception {
		try { BackendProcessManager.validateBundle(bundle); }
		catch (IOException expected) { return; }
		throw new AssertionError("Invalid bundle accepted");
	}

	private static void await(BooleanSupplier condition) throws Exception {
		long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(8);
		while (!condition.getAsBoolean()) {
			if (System.nanoTime() > deadline) { throw new AssertionError("Startup state did not arrive"); }
			Thread.sleep(20);
		}
	}
}
