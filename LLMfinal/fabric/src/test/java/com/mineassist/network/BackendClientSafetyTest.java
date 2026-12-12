package com.mineassist.network;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.atomic.AtomicInteger;

public final class BackendClientSafetyTest {
	private BackendClientSafetyTest() {
	}

	public static void main(String[] args) throws Exception {
		assertCancellationClosesTransport();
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

	private static void assertCancellationClosesTransport() throws Exception {
		try (var listener = new ServerSocket(0, 1, java.net.InetAddress.getByName("127.0.0.1"))) {
			var headersSent = new CountDownLatch(1);
			var disconnected = new CountDownLatch(1);
			var failure = new AtomicReference<Throwable>();
			Thread peer = new Thread(() -> {
				try (var connection = listener.accept()) {
					connection.setSoTimeout(2_000);
					var input = new java.io.BufferedReader(new java.io.InputStreamReader(connection.getInputStream(), StandardCharsets.US_ASCII));
					String line;
					while ((line = input.readLine()) != null && !line.isEmpty()) {
						// Read the complete request before simulating a stalled response body.
					}
					var output = connection.getOutputStream();
					output.write("HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\n".getBytes(StandardCharsets.US_ASCII));
					output.flush();
					headersSent.countDown();
					if (input.read() != -1) {
						throw new AssertionError("Cancellation should close the stalled HTTP connection");
					}
				} catch (Throwable error) {
					failure.set(error);
				} finally {
					disconnected.countDown();
				}
			}, "mineassist-cancellation-test");
			peer.setDaemon(true);
			peer.start();
			var client = new BackendClient("http://127.0.0.1:" + listener.getLocalPort());
			var pending = client.health();
			try {
				if (!headersSent.await(2, TimeUnit.SECONDS)) {
					throw new AssertionError("Cancellation test did not receive response headers", failure.get());
				}
				pending.cancel(true);
				if (!disconnected.await(2, TimeUnit.SECONDS) || failure.get() != null) {
					throw new AssertionError("Cancellation must reach the actual HTTP transport", failure.get());
				}
			} finally {
				pending.cancel(true);
				peer.join(2_500);
			}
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
