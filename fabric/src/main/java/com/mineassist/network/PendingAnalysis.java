package com.mineassist.network;

import java.util.Objects;
import java.util.concurrent.CompletableFuture;

/** Identity and cancellation state shared by routing and analysis for one question. */
public final class PendingAnalysis {
	private final long startedNanos = System.nanoTime();
	private CompletableFuture<?> future;
	private boolean cancelled;

	public long startedNanos() {
		return startedNanos;
	}

	public synchronized void attach(CompletableFuture<?> next) {
		Objects.requireNonNull(next);
		if (cancelled) {
			next.cancel(true);
		} else {
			future = next;
		}
	}

	public synchronized void cancel() {
		cancelled = true;
		if (future != null) {
			future.cancel(true);
		}
	}
}
