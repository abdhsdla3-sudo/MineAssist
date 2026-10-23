package com.mineassist.network;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;

public final class BackendClientSafetyTest {
	private BackendClientSafetyTest() {
	}

	public static void main(String[] args) throws Exception {
		for (String url : new String[]{null, "", "invalid URI", "http://example.com", "https://127.0.0.1", "http://user@localhost", "http://127.0.0.1/path", "http://127.0.0.1?token=secret", "http://localhost:0", "http://localhost:65536", "http://127.0.0.1#fragment"}) {
			var client = new BackendClient(url);
			assertFails(client.health());
			assertFails(client.echo("{}"));
			assertFails(client.assist("{}"));
			assertFails(client.route("질문"));
		}

		HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
		AtomicInteger behavior = new AtomicInteger();
		AtomicInteger redirectVisits = new AtomicInteger();
		AtomicInteger requestVisits = new AtomicInteger();
		for (String path : new String[]{"/echo", "/assist"}) {
			server.createContext(path, exchange -> {
				requestVisits.incrementAndGet();
				exchange.sendResponseHeaders(204, -1);
				exchange.close();
			});
		}
		server.createContext("/redirect-target", exchange -> {
			redirectVisits.incrementAndGet();
			exchange.sendResponseHeaders(204, -1);
			exchange.close();
		});
		server.createContext("/health", exchange -> {
			int selected = behavior.get();
			int status = selected == 1 ? 503 : selected == 2 ? 302 : 200;
			if (selected == 2) {
				exchange.getResponseHeaders().add("Location", "/redirect-target");
			}
			String json = switch (selected) {
				case 3 -> "x".repeat(1_048_577);
				case 4 -> "null";
				case 5 -> "{invalid";
				case 6 -> "{\"status\":\"ok\",\"service\":\"other\",\"version\":\"1\",\"apiVersion\":1}";
				default -> "{\"status\":\"ok\",\"service\":\"mineassist-backend\",\"version\":\"test\",\"apiVersion\":1}";
			};
			byte[] body = json.getBytes(StandardCharsets.UTF_8);
			exchange.sendResponseHeaders(status, body.length);
			if (selected == 7) {
				try {
					Thread.sleep(4_000);
				} catch (InterruptedException interrupted) {
					Thread.currentThread().interrupt();
				}
			}
			try (var output = exchange.getResponseBody()) {
				output.write(body);
			} catch (java.io.IOException ignored) {
				// Oversized response tests intentionally cancel the connection.
			} finally {
				exchange.close();
			}
		});
		server.start();
		try {
			var client = new BackendClient("http://127.0.0.1:" + server.getAddress().getPort() + "/");
			for (String body : new String[]{null, "x".repeat(1_048_577), "가".repeat(349_526)}) {
				assertFails(client.echo(body));
				assertFails(client.assist(body));
			}
			if (requestVisits.get() != 0) {
				throw new AssertionError("Oversized or null request bodies must not be transmitted");
			}
			if (!"test".equals(client.health().get(5, TimeUnit.SECONDS).version())) {
				throw new AssertionError("Valid local health response was lost");
			}
			for (int selected = 1; selected <= 7; selected++) {
				behavior.set(selected);
				Throwable failure = assertFails(client.health());
				if (selected == 7 && !(failure instanceof TimeoutException || failure instanceof java.net.http.HttpTimeoutException)) {
					throw new AssertionError("Stalled response body must hit the total request deadline", failure);
				}
			}
			if (redirectVisits.get() != 0) {
				throw new AssertionError("Backend redirects must not be followed");
			}
			behavior.set(0);
			client.health().get(5, TimeUnit.SECONDS);
		} finally {
			server.stop(0);
		}
	}

	private static Throwable assertFails(CompletableFuture<?> future) throws Exception {
		try {
			future.get(5, TimeUnit.SECONDS);
			throw new AssertionError("Unsafe or invalid Backend request succeeded");
		} catch (ExecutionException expected) {
			// The error must be asynchronous so normal command handling can recover.
			return expected.getCause();
		}
	}
}
