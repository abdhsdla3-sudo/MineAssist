package com.mineassist.network;

import com.mineassist.dto.BackendEchoDto;
import com.mineassist.dto.BackendHealthDto;
import com.mineassist.serialization.MineAssistJson;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class BackendClient {
	public static final String DEFAULT_BASE_URL = "http://127.0.0.1:8765";
	private static final Duration CONNECT_TIMEOUT = Duration.ofSeconds(2);
	private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(3);
	private static final BackendClient INSTANCE = new BackendClient(
		System.getProperty("mineassist.backendUrl", DEFAULT_BASE_URL)
	);

	private final HttpClient httpClient;
	private final URI baseUri;

	public BackendClient(String baseUrl) {
		baseUri = URI.create(stripTrailingSlash(baseUrl));
		httpClient = HttpClient.newBuilder()
			.connectTimeout(CONNECT_TIMEOUT)
			.build();
	}

	public static BackendClient getInstance() {
		return INSTANCE;
	}

	public CompletableFuture<BackendHealthDto> health() {
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/health"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.GET()
			.build();
		return send(request, BackendHealthDto.class);
	}

	public CompletableFuture<BackendEchoDto> echo(String json) {
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/echo"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
			.build();
		return send(request, BackendEchoDto.class);
	}

	private <T> CompletableFuture<T> send(HttpRequest request, Class<T> responseType) {
		return httpClient.sendAsync(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8))
			.thenApply(response -> {
				if (response.statusCode() < 200 || response.statusCode() >= 300) {
					throw new BackendRequestException("Backend returned HTTP " + response.statusCode());
				}
				return MineAssistJson.deserialize(response.body(), responseType);
			});
	}

	private static String stripTrailingSlash(String value) {
		return value.endsWith("/") ? value.substring(0, value.length() - 1) : value;
	}
}
