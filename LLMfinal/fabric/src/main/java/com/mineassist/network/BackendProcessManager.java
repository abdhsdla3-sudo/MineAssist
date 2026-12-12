package com.mineassist.network;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mineassist.dto.BackendHealthDto;
import com.mineassist.dto.ManagedBackendDto;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Runs only on a daemon worker. It never kills a process, including its own shared child. */
public final class BackendProcessManager implements AutoCloseable {
	public enum State { WAITING_SINGLEPLAYER, DISABLED, PROBING, ACQUIRING_LOCK, STARTING, WAITING_HEALTH, READY_REUSED, READY_OWNED, FAILED, STOPPED }
	private final Path gameDirectory;
	private final BackendClient backend;
	@FunctionalInterface
	interface ProcessLauncher { Process start(ProcessBuilder builder) throws IOException; }
	private final ProcessLauncher launcher;
	private final String clientId = UUID.randomUUID().toString();
	private final ScheduledExecutorService worker = Executors.newSingleThreadScheduledExecutor(runnable -> {
		Thread thread = new Thread(runnable, "MineAssist-backend-startup");
		thread.setDaemon(true);
		return thread;
	});
	private volatile State state = State.WAITING_SINGLEPLAYER;
	private volatile String reason = "waiting";
	private volatile boolean singleplayer;
	private volatile boolean closed;
	private volatile ManagedBackendDto managed;
	private Process ownedProcess;
	private String ownedInstance;

	public BackendProcessManager(Path gameDirectory, BackendClient backend) {
		this(gameDirectory, backend, ProcessBuilder::start);
	}

	BackendProcessManager(Path gameDirectory, BackendClient backend, ProcessLauncher launcher) {
		this.gameDirectory = gameDirectory.toAbsolutePath().normalize();
		this.backend = backend;
		this.launcher = launcher;
		worker.execute(() -> probe(false));
		worker.scheduleWithFixedDelay(this::renew, 10, 10, TimeUnit.SECONDS);
	}

	public State state() { return closed ? State.STOPPED : state; }
	public String reason() { return reason; }

	public void setSingleplayer(boolean active) {
		if (closed || active == singleplayer) { return; }
		singleplayer = active;
		if (active) {
			worker.execute(() -> probe(true));
		} else {
			worker.execute(this::release);
		}
	}

	public void retry() {
		if (!closed && singleplayer && (state == State.FAILED || state == State.WAITING_SINGLEPLAYER || state == State.DISABLED)) {
			worker.execute(() -> probe(true));
		}
	}

	private BackendHealthDto health(long deadline) {
		var future = backend.readiness();
		try { return future.get(Math.max(1, Math.min(3500, TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime()))), TimeUnit.MILLISECONDS); }
		catch (InterruptedException interrupted) { future.cancel(true); Thread.currentThread().interrupt(); return null; }
		catch (Exception error) { future.cancel(true); return null; }
	}

	private void ready(BackendHealthDto health) {
		if (closed) { return; }
		managed = health.managed() != null && health.managed().leaseProtocolVersion() == 1 ? health.managed() : null;
		state = managed != null && managed.instanceId().equals(ownedInstance) && ownedProcess != null && ownedProcess.isAlive()
			? State.READY_OWNED : State.READY_REUSED;
		reason = "ready";
		if (singleplayer) { renew(); }
	}

	private void probe(boolean allowStart) {
		if (closed) { return; }
		long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(20);
		try {
			state = State.PROBING;
			BackendHealthDto existing = health(deadline);
			if (closed) { return; }
			if (existing != null) { ready(existing); return; }
			managed = null;
			if (!allowStart || !singleplayer) { state = State.WAITING_SINGLEPLAYER; reason = "waiting"; return; }
			if (!System.getProperty("os.name").toLowerCase(Locale.ROOT).contains("windows")) { fail("unsupported"); return; }
			JsonObject config = new JsonObject();
			Path configPath = gameDirectory.resolve("config/mineassist.json");
			if (Files.exists(configPath)) {
				if (Files.size(configPath) > 16384) { throw new IOException("Config too large"); }
				config = JsonParser.parseString(Files.readString(configPath, StandardCharsets.UTF_8)).getAsJsonObject();
			}
			if (config.has("autoStartBackend") && (!config.get("autoStartBackend").isJsonPrimitive() || !config.getAsJsonPrimitive("autoStartBackend").isBoolean())) { throw new IOException("Invalid automatic startup setting"); }
			if (config.has("backendDirectory") && (!config.get("backendDirectory").isJsonPrimitive() || !config.getAsJsonPrimitive("backendDirectory").isString())) { throw new IOException("Invalid Backend directory setting"); }
			if (config.has("ollamaModel") && (!config.get("ollamaModel").isJsonPrimitive() || !config.getAsJsonPrimitive("ollamaModel").isString()
				|| config.get("ollamaModel").getAsString().isBlank() || config.get("ollamaModel").getAsString().length() > 200)) { throw new IOException("Invalid Ollama model setting"); }
			if (config.has("autoStartBackend") && !config.get("autoStartBackend").getAsBoolean()) { state = State.DISABLED; reason = "disabled"; return; }
			if (backend.endpoint() == null) { fail("endpoint"); return; }
			String directory = config.has("backendDirectory") ? config.get("backendDirectory").getAsString() : null;
			Path bundle = directory == null ? gameDirectory.resolve("mineassist/backend/" + bundledBackendVersion()) : Path.of(directory);
			if (!bundle.isAbsolute() || bundle.toString().startsWith("\\\\")) { fail("bundle"); return; }
			if (!Files.isRegularFile(bundle.resolve("manifest.json"))) { fail("missing_bundle"); return; }
			validateBundle(bundle);
			Path python = bundledPython(bundle);
			Path lockDirectory = gameDirectory.resolve("mineassist");
			Files.createDirectories(lockDirectory);
			int port = backend.endpoint().getPort() == -1 ? 80 : backend.endpoint().getPort();
			state = State.ACQUIRING_LOCK;
			try (FileChannel channel = FileChannel.open(lockDirectory.resolve("backend-start-" + port + ".lock"), StandardOpenOption.CREATE, StandardOpenOption.WRITE)) {
				FileLock acquired = null;
				while (!closed && singleplayer && System.nanoTime() < deadline && acquired == null) {
					try { acquired = channel.tryLock(); } catch (OverlappingFileLockException ignored) { }
					if (acquired == null) { Thread.sleep(250); }
				}
				if (acquired == null) { fail("timeout"); return; }
				try (FileLock lock = acquired) {
					existing = health(deadline);
					if (existing != null) { ready(existing); return; }
					if (closed || !singleplayer) { return; }
					if (System.nanoTime() >= deadline) { fail("timeout"); return; }
					state = State.STARTING;
					ownedInstance = UUID.randomUUID().toString();
					String host = backend.endpoint().getHost().replace("[", "").replace("]", "");
					var command = new ArrayList<>(python == null ? List.of("py", "-3") : List.of(python.toString(), "-I", "-B"));
					command.addAll(List.of("-X", "utf8", bundle.resolve("bundle.py").toString(),
						"--host", host, "--port", Integer.toString(port), "--managed-instance", ownedInstance));
					try {
						var builder = new ProcessBuilder(command)
							.directory(python == null ? bundle.toFile() : python.getParent().toFile())
							.redirectOutput(ProcessBuilder.Redirect.DISCARD).redirectError(ProcessBuilder.Redirect.DISCARD);
						if (config.has("ollamaModel")) {
							builder.environment().put("MINEASSIST_LLM_PROVIDER", "ollama");
							builder.environment().put("MINEASSIST_LLM_MODEL", config.get("ollamaModel").getAsString());
							builder.environment().put("MINEASSIST_LLM_URL", "http://127.0.0.1:11434");
							builder.environment().put("MINEASSIST_LLM_TIMEOUT", "60");
						}
						ownedProcess = launcher.start(builder);
					} catch (IOException missingPython) { fail("python"); return; }
					state = State.WAITING_HEALTH;
					while (!closed && singleplayer && System.nanoTime() < deadline) {
						existing = health(deadline);
						if (existing != null) { ready(existing); return; }
						if (!ownedProcess.isAlive()) { fail("process"); return; }
						Thread.sleep(250);
					}
					if (!closed) { fail("timeout"); }
				}
			}
		} catch (InterruptedException interrupted) {
			Thread.currentThread().interrupt();
		} catch (Exception error) {
			if (!closed) { fail("bundle"); }
		}
	}

	static Path bundledPython(Path bundle) throws Exception {
		Path runtime = bundle.resolve("runtime").toAbsolutePath().normalize();
		if (Files.notExists(runtime, LinkOption.NOFOLLOW_LINKS)) { return null; }
		if (!Files.isDirectory(runtime, LinkOption.NOFOLLOW_LINKS) || !runtime.toRealPath().equals(runtime)) {
			throw new IOException("Invalid bundled Python directory");
		}
		JsonObject expected;
		try (var input = BackendProcessManager.class.getResourceAsStream("/mineassist/runtime-sha256.json")) {
			if (input == null) { throw new IOException("Missing Python runtime checksums"); }
			expected = JsonParser.parseString(new String(input.readAllBytes(), StandardCharsets.UTF_8)).getAsJsonObject();
		}
		try (var paths = Files.list(runtime)) {
			if (paths.count() != expected.size()) { throw new IOException("Unexpected Python runtime contents"); }
		}
		for (var entry : expected.entrySet()) {
			Path path = runtime.resolve(entry.getKey());
			if (!Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS) || Files.size(path) > 16777216) {
				throw new IOException("Invalid Python runtime file");
			}
			var digest = MessageDigest.getInstance("SHA-256");
			try (var input = new DigestInputStream(Files.newInputStream(path), digest)) {
				input.transferTo(OutputStream.nullOutputStream());
			}
			if (!HexFormat.of().formatHex(digest.digest()).equals(entry.getValue().getAsString())) {
				throw new IOException("Python runtime checksum mismatch");
			}
		}
		return runtime.resolve("python.exe");
	}

	private static JsonObject bundledManifest() throws IOException {
		try (var input = BackendProcessManager.class.getResourceAsStream("/mineassist/backend-manifest.json")) {
			if (input == null) { throw new IOException("Missing bundled manifest"); }
			return JsonParser.parseString(new String(input.readAllBytes(), StandardCharsets.UTF_8)).getAsJsonObject();
		}
	}

	/** Backend version this mod build was packaged with; also the default install folder name. */
	public static String bundledBackendVersion() throws IOException {
		JsonObject manifest = bundledManifest();
		String version = manifest.has("backendVersion") && manifest.get("backendVersion").isJsonPrimitive()
			? manifest.get("backendVersion").getAsString() : "";
		// Used as a path segment, so accept only plain x.y.z.
		if (!version.matches("[0-9]+\\.[0-9]+\\.[0-9]+")) { throw new IOException("Invalid bundled Backend version"); }
		return version;
	}

	public static void validateBundle(Path bundle) throws Exception {
		JsonObject expected = bundledManifest();
		Path root = bundle.toAbsolutePath().normalize();
		if (Files.isSymbolicLink(root) || Files.isSymbolicLink(root.resolve("manifest.json")) || Files.size(root.resolve("manifest.json")) > 262144) { throw new IOException("Invalid manifest"); }
		JsonObject installed = JsonParser.parseString(Files.readString(root.resolve("manifest.json"), StandardCharsets.UTF_8)).getAsJsonObject();
		if (!expected.equals(installed)) { throw new IOException("Bundle does not match this mod build"); }
		long total = 0;
		for (var entry : expected.getAsJsonObject("files").entrySet()) {
			Path path = root.resolve(entry.getKey()).normalize();
			if (!path.startsWith(root) || !Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) { throw new IOException("Invalid bundle file"); }
			for (Path parent = path; parent != null && parent.startsWith(root); parent = parent.getParent()) {
				if (Files.isSymbolicLink(parent) || !parent.toRealPath().equals(parent.toAbsolutePath().normalize())) { throw new IOException("Bundle links forbidden"); }
			}
			long size = Files.size(path);
			total += size;
			if (size > 2097152 || total > 33554432) { throw new IOException("Bundle too large"); }
			String digest = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(path)));
			if (!digest.equals(entry.getValue().getAsString())) { throw new IOException("Bundle checksum mismatch"); }
		}
	}

	private void renew() {
		ManagedBackendDto current = managed;
		if (closed || !singleplayer || current == null) { return; }
		try { backend.lease(current.instanceId(), clientId, "renew").get(3500, TimeUnit.MILLISECONDS); }
		catch (Exception error) { managed = null; fail("connection"); }
	}

	private void release() {
		ManagedBackendDto current = managed;
		if (current != null) { backend.lease(current.instanceId(), clientId, "release"); }
	}

	private void fail(String why) { state = State.FAILED; reason = why; }

	@Override
	public void close() {
		closed = true;
		release();
		worker.shutdownNow();
		state = State.STOPPED;
		// A managed server exits on its own only after all clients/jobs and the idle grace period.
	}
}
