package com.mineassist.network;

import com.mineassist.dto.BackendEchoDto;
import com.mineassist.dto.BackendAssistantDto;
import com.mineassist.dto.BackendRouteDto;
import com.mineassist.dto.LogicIntentDto;
import com.google.gson.JsonObject;
import com.mineassist.dto.BackendHealthDto;
import com.mineassist.dto.ManagedLeaseDto;
import com.mineassist.dto.BuildCatalogDto;
import com.mineassist.serialization.MineAssistJson;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class BackendClient {
	public static final String DEFAULT_BASE_URL = "http://127.0.0.1:8765";
	public static final int MAX_REQUEST_BYTES = 1_048_576;
	private static final Duration CONNECT_TIMEOUT = Duration.ofSeconds(2);
	private static final Duration REQUEST_TIMEOUT = Duration.ofSeconds(3);
	private static final BackendClient INSTANCE = new BackendClient(
		System.getProperty("mineassist.backendUrl", DEFAULT_BASE_URL)
	);

	private final HttpClient httpClient;
	private final URI baseUri;

	public BackendClient(String baseUrl) {
		URI endpoint = null;
		try {
			URI candidate = URI.create(baseUrl);
			String host = candidate.getHost();
			if ("http".equals(candidate.getScheme()) && host != null
				&& (host.equalsIgnoreCase("localhost") || host.equals("127.0.0.1") || host.equals("[::1]") || host.equals("::1"))
				&& candidate.getUserInfo() == null && candidate.getQuery() == null && candidate.getFragment() == null
				&& (candidate.getPath().isEmpty() || candidate.getPath().equals("/"))
				&& (candidate.getPort() == -1 || candidate.getPort() > 0 && candidate.getPort() <= 65535)) {
				endpoint = candidate;
			}
		} catch (IllegalArgumentException | NullPointerException ignored) {
			// A malformed user setting disables requests rather than crashing class initialization.
		}
		baseUri = endpoint;
		httpClient = HttpClient.newBuilder()
			.connectTimeout(CONNECT_TIMEOUT)
			.build();
	}

	public static BackendClient getInstance() {
		return INSTANCE;
	}

	public URI endpoint() {
		return baseUri;
	}

	public CompletableFuture<ManagedLeaseDto> lease(String instanceId, String clientId, String action) {
		if (baseUri == null) {
			return invalidEndpoint();
		}
		JsonObject body = new JsonObject();
		body.addProperty("instanceId", instanceId);
		body.addProperty("clientId", clientId);
		body.addProperty("action", action);
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/managed/lease"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(body.toString(), StandardCharsets.UTF_8)).build();
		return send(request, ManagedLeaseDto.class);
	}

	public CompletableFuture<BackendHealthDto> health() {
		return health(true);
	}

	public CompletableFuture<BackendHealthDto> readiness() {
		return health(false);
	}

	private CompletableFuture<BackendHealthDto> health(boolean includeModel) {
		if (baseUri == null) {
			return invalidEndpoint();
		}
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve(includeModel ? "/health" : "/health?readiness=1"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.GET()
			.build();
		return send(request, BackendHealthDto.class);
	}

	public CompletableFuture<BuildCatalogDto> buildCatalog() {
		if (baseUri == null) { return invalidEndpoint(); }
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/build/catalog"))
			.timeout(REQUEST_TIMEOUT).header("Accept", "application/json").GET().build();
		return send(request, BuildCatalogDto.class);
	}

	public CompletableFuture<BackendEchoDto> echo(String json) {
		if (baseUri == null) {
			return invalidEndpoint();
		}
		if (!validRequestBody(json)) {
			return invalidRequestBody();
		}
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/echo"))
			.timeout(REQUEST_TIMEOUT)
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
			.build();
		return send(request, BackendEchoDto.class);
	}

	public CompletableFuture<BackendAssistantDto> assist(String json) {
		if (baseUri == null) {
			return invalidEndpoint();
		}
		if (!validRequestBody(json)) {
			return invalidRequestBody();
		}
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/assist"))
			.timeout(Duration.ofSeconds(65))
			.header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
			.build();
		return send(request, BackendAssistantDto.class);
	}

	public CompletableFuture<BackendRouteDto> route(String question) {
		if (baseUri == null) {
			return invalidEndpoint();
		}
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

	public CompletableFuture<LogicIntentDto> logicIntent(String question) {
		if (baseUri == null) { return invalidEndpoint(); }
		if (question == null || question.isBlank() || question.length() > 500) { return invalidRequestBody(); }
		JsonObject body = new JsonObject();
		body.addProperty("question", question);
		HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/logic/intent"))
			.timeout(Duration.ofSeconds(65)).header("Accept", "application/json")
			.header("Content-Type", "application/json; charset=utf-8")
			.POST(HttpRequest.BodyPublishers.ofString(body.toString(), StandardCharsets.UTF_8)).build();
		return send(request, LogicIntentDto.class);
	}

	private <T> CompletableFuture<T> send(HttpRequest request, Class<T> responseType) {
		HttpResponse.BodyHandler<String> handler = info -> new LimitedBodySubscriber<>(
			HttpResponse.BodySubscribers.ofString(StandardCharsets.UTF_8), 1_048_576
		);
		var transport = httpClient.sendAsync(request, handler);
		var completion = transport.thenApply(response -> {
				if (response.statusCode() < 200 || response.statusCode() >= 300) {
					throw new BackendRequestException("Backend returned HTTP " + response.statusCode());
				}
				T result = MineAssistJson.deserialize(response.body(), responseType);
				if (result == null) {
					throw new BackendRequestException("Backend returned a null response");
				}
				return result;
			}).orTimeout(request.timeout().orElse(REQUEST_TIMEOUT).toMillis(), TimeUnit.MILLISECONDS);
		completion.whenComplete((result, error) -> {
				if (error != null) {
					// HttpRequest timeout alone does not bound a body stalled after headers.
					transport.cancel(true);
				}
			});
		return completion;
	}

	private static boolean validRequestBody(String json) {
		return json != null && json.length() <= MAX_REQUEST_BYTES && json.getBytes(StandardCharsets.UTF_8).length <= MAX_REQUEST_BYTES;
	}

	private static <T> CompletableFuture<T> invalidRequestBody() {
		return CompletableFuture.failedFuture(new BackendRequestException("Backend request body must not exceed 1 MiB of UTF-8 data"));
	}

	private static <T> CompletableFuture<T> invalidEndpoint() {
		return CompletableFuture.failedFuture(new BackendRequestException("Backend URL must be a local HTTP origin without credentials or path"));
	}
}
