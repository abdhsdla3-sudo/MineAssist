package com.mineassist.network;

import com.mineassist.dto.BackendEchoDto;
import com.mineassist.dto.BackendAssistantDto;
import com.mineassist.dto.BackendRouteDto;
import com.google.gson.JsonObject;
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

	public CompletableFuture<BackendAssistantDto> assist(String json) {
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/assist"))
			.timeout(Duration.ofSeconds(65))
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
			.build();
		return send(request, BackendAssistantDto.class);
	}

	public CompletableFuture<BackendRouteDto> route(String question) {
		JsonObject payload = new JsonObject();
		payload.addProperty("question", question);
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/route"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(payload.toString(), StandardCharsets.UTF_8))
			.build();
		return send(request, BackendRouteDto.class);
	}

	private <T> CompletableFuture<T> send(HttpRequest request, Class<T> responseType) {
		HttpResponse.BodyHandler<String> handler = info -> new LimitedBodySubscriber<>(
			HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8), 1_048_576
		);
		return httpClient.sendAsync(request, handler)
			.thenApply(response -> {
				if (response.statusCode() < 200 || response.statusCode() >= 300) {
					throw new BackendRequestException("Backend returned HTTP " + response.statusCode());
				}
				T result = MineAssistJson.deserialize(response.body(), responseType);
				if (result == null) {
					throw new BackendRequestException("Backend returned a null response");
				}
				return result;
			});
	}

	private static String stripTrailingSlash(String value) {
		return value.endsWith("/") ? value.substring(0, value.length() - 1) : value;
	}
}
