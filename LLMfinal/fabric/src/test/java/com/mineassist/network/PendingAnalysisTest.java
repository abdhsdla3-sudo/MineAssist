package com.mineassist.network;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.UUID;

public final class PendingAnalysisTest {
	private PendingAnalysisTest() {
	}

	public static void main(String[] args) {
		var pending = new PendingAnalysis();
		var route = CompletableFuture.completedFuture("basic");
		pending.attach(route);
		var analysis = new CompletableFuture<String>();
		pending.attach(analysis);
		pending.cancel();
		pending.cancel();
		require(analysis.isCancelled() && !route.isCancelled(), "Only the active stage should be cancelled");
		var lateStage = new CompletableFuture<String>();
		pending.attach(lateStage);
		require(lateStage.isCancelled(), "Attaching after cancellation must not restart the question");
		var requests = new ConcurrentHashMap<UUID, PendingAnalysis>();
		var player = UUID.randomUUID();
		requests.put(player, pending);
		requests.remove(player, pending);
		var retry = new PendingAnalysis();
		requests.put(player, retry);
		require(!requests.remove(player, pending) && requests.get(player) == retry, "A previous question's callback must not remove a retry");
	}

	private static void require(boolean condition, String message) {
		if (!condition) {
			throw new AssertionError(message);
		}
	}
}
