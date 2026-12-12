package com.mineassist.build;

import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

/** Server-owned state core. Catalog authorization, world reads, scheduling and persistence are caller responsibilities. */
public final class BuildSession {
	public enum State { SELECTING, MATERIAL_CHECK, ANCHOR_PENDING, PREFLIGHT, ACTIVE_STEP, VERIFYING, NEEDS_MATERIALS, NEEDS_FIX, PAUSED, COMMISSIONING, COMPLETED, CANCELLED }
	public enum Verdict { PASS, FAIL, UNKNOWN }
	public enum Kind { ENVIRONMENT, PLACE, OPERATION }
	public record Step(String id, Kind kind, List<String> dependsOn) {
		public Step {
			if (id == null || !id.matches("[a-z0-9][a-z0-9_.-]{0,99}") || kind == null || dependsOn == null || dependsOn.size() > 96) { throw new IllegalArgumentException("Invalid step"); }
			dependsOn = List.copyOf(dependsOn);
		}
	}
	public record PlanRef(String contentHash, List<Step> steps) {
		public PlanRef {
			if (contentHash == null || !contentHash.matches("sha256:[0-9a-f]{64}") || steps == null || steps.size() < 3 || steps.size() > 66) { throw new IllegalArgumentException("Invalid bounded plan reference"); }
			steps = List.copyOf(steps);
			Set<String> seen = new HashSet<>();
			for (int index = 0; index < steps.size(); index++) {
				Step step = steps.get(index);
				Kind expected = index == 0 ? Kind.ENVIRONMENT : index == steps.size() - 1 ? Kind.OPERATION : Kind.PLACE;
				if (step.kind() != expected || seen.contains(step.id()) || !seen.containsAll(step.dependsOn()) || new HashSet<>(step.dependsOn()).size() != step.dependsOn().size()) {
					throw new IllegalArgumentException("Invalid step order or dependencies");
				}
				seen.add(step.id());
			}
		}
	}
	public record Anchor(int x, int y, int z, String facing) {
		public Anchor {
			if (Math.abs((long) x) > 29_999_984 || Math.abs((long) z) > 29_999_984 || Math.abs((long) y) > 2048 || facing == null || !Set.of("north", "east", "south", "west").contains(facing)) { throw new IllegalArgumentException("Invalid fixed anchor"); }
		}
	}
	public record Token(UUID sessionId, UUID worldId, String dimension, String contentHash, long revision, String stepId) { }
	public record View(UUID sessionId, UUID ownerId, UUID worldId, String dimension, String contentHash, long revision, State state, State pausedFrom, Anchor anchor, boolean anchorConfirmed, String stepId, Set<String> verifiedSteps, Verdict lastVerdict, long placementProofAtTick) {
		public View { verifiedSteps = Set.copyOf(verifiedSteps); }
	}

	private final Thread ownerThread = Thread.currentThread();
	private final UUID sessionId = UUID.randomUUID();
	private final UUID ownerId;
	private final UUID worldId;
	private final String dimension;
	private final Set<String> verified = new HashSet<>();
	private PlanRef plan;
	private State state = State.SELECTING;
	private State pausedFrom;
	private State retryState;
	private State afterPreflight = State.ACTIVE_STEP;
	private State afterPreflightRetry;
	private Anchor anchor;
	private boolean anchorConfirmed;
	private boolean operationPending;
	private long revision;
	private int cursor;
	private long proofRevision = -1;
	private long proofTick = -1;
	private Verdict lastVerdict = Verdict.UNKNOWN;

	public BuildSession(UUID ownerId, UUID worldId, String dimension) {
		this.ownerId = Objects.requireNonNull(ownerId);
		this.worldId = Objects.requireNonNull(worldId);
		if (dimension == null || !dimension.matches("[a-z0-9_.-]+:[a-z0-9_./-]+") || dimension.length() > 120) { throw new IllegalArgumentException("Invalid dimension"); }
		this.dimension = dimension;
	}

	public void select(PlanRef plan) {
		require(State.SELECTING);
		this.plan = Objects.requireNonNull(plan);
		state = State.MATERIAL_CHECK;
		changed();
	}

	public void materials(Verdict verdict) {
		thread();
		Objects.requireNonNull(verdict);
		State phase = phase();
		if (phase != State.MATERIAL_CHECK && phase != State.ACTIVE_STEP) { throw new IllegalStateException("Materials are not being checked"); }
		if (verdict == Verdict.PASS) { state = phase == State.MATERIAL_CHECK ? State.ANCHOR_PENDING : State.ACTIVE_STEP; retryState = null; }
		else if (verdict == Verdict.FAIL) { retryState = phase; state = State.NEEDS_MATERIALS; }
		lastVerdict = verdict;
		changed();
	}

	public void anchor(Anchor candidate) {
		require(State.ANCHOR_PENDING);
		anchor = Objects.requireNonNull(candidate);
		changed();
	}

	public void confirmAnchor() {
		require(State.ANCHOR_PENDING);
		if (anchor == null) { throw new IllegalStateException("Anchor confirmation is required"); }
		anchorConfirmed = true;
		state = State.PREFLIGHT;
		changed();
	}

	public void preflight(Verdict verdict) {
		thread();
		Objects.requireNonNull(verdict);
		if (phase() != State.PREFLIGHT || !anchorConfirmed) { throw new IllegalStateException("Preflight is not active"); }
		if (verdict == Verdict.PASS) {
			verified.add(plan.steps().getFirst().id());
			if (cursor == 0) { cursor = 1; }
			state = afterPreflight;
			retryState = state == State.NEEDS_FIX || state == State.NEEDS_MATERIALS ? afterPreflightRetry : null;
		} else if (verdict == Verdict.FAIL) { state = State.NEEDS_FIX; retryState = State.PREFLIGHT; }
		lastVerdict = verdict;
		changed();
	}

	public Token beginCheck() {
		thread();
		if (phase() != State.ACTIVE_STEP || plan.steps().get(cursor).kind() != Kind.PLACE) { throw new IllegalStateException("No placement step to inspect"); }
		state = State.VERIFYING;
		retryState = null;
		changed();
		return token();
	}

	public boolean applyCheck(Token token, Verdict verdict, long observedAtTick) {
		thread();
		Objects.requireNonNull(verdict);
		if (state != State.VERIFYING || !matches(token)) { return false; }
		if (observedAtTick < 0) { throw new IllegalArgumentException("Invalid observation tick"); }
		state = verdict == Verdict.FAIL ? State.NEEDS_FIX : State.ACTIVE_STEP;
		retryState = verdict == Verdict.FAIL ? State.ACTIVE_STEP : null;
		lastVerdict = verdict;
		changed();
		if (verdict == Verdict.PASS) { verified.add(plan.steps().get(cursor).id()); proofRevision = revision; proofTick = observedAtTick; }
		return true;
	}

	public void next(long currentTick) {
		require(State.ACTIVE_STEP);
		if (proofRevision != revision || currentTick < proofTick || currentTick - proofTick > 1 || !verified.containsAll(plan.steps().get(cursor).dependsOn())) {
			throw new IllegalStateException("Next requires a fresh server check and verified dependencies");
		}
		cursor++;
		state = plan.steps().get(cursor).kind() == Kind.OPERATION ? State.COMMISSIONING : State.ACTIVE_STEP;
		changed();
	}

	public void previous() {
		thread();
		if (phase() != State.ACTIVE_STEP && phase() != State.COMMISSIONING) { throw new IllegalStateException("Previous is unavailable"); }
		cursor = Math.max(1, cursor - 1);
		state = State.ACTIVE_STEP;
		retryState = null;
		changed();
	}

	public Token beginOperation() {
		thread();
		if (phase() != State.COMMISSIONING || operationPending || !verified.containsAll(plan.steps().getLast().dependsOn())) { throw new IllegalStateException("Operation test is not ready"); }
		state = State.COMMISSIONING;
		retryState = null;
		changed();
		operationPending = true;
		return token();
	}

	public boolean applyOperation(Token token, Verdict verdict) {
		thread();
		Objects.requireNonNull(verdict);
		if (state != State.COMMISSIONING || !operationPending || !matches(token)) { return false; }
		state = verdict == Verdict.PASS ? State.COMPLETED : verdict == Verdict.FAIL ? State.NEEDS_FIX : State.COMMISSIONING;
		retryState = verdict == Verdict.FAIL ? State.COMMISSIONING : null;
		lastVerdict = verdict;
		changed();
		if (verdict == Verdict.PASS) { verified.add(plan.steps().getLast().id()); }
		return true;
	}

	public void pause() {
		thread();
		if (state == State.PAUSED) { return; }
		if (terminal()) { throw new IllegalStateException("Terminal session cannot be paused"); }
		pausedFrom = state == State.VERIFYING ? State.ACTIVE_STEP : state;
		state = State.PAUSED;
		changed();
	}

	public void resume(UUID currentWorld, String currentDimension) {
		require(State.PAUSED);
		if (!worldId.equals(currentWorld) || !dimension.equals(currentDimension)) { throw new IllegalStateException("Session belongs to another world or dimension"); }
		if (anchorConfirmed) {
			if (pausedFrom != State.PREFLIGHT && !(pausedFrom == State.NEEDS_FIX && retryState == State.PREFLIGHT)) {
				afterPreflight = pausedFrom;
				afterPreflightRetry = retryState;
			}
			state = State.PREFLIGHT;
		}
		else { state = pausedFrom; }
		pausedFrom = null;
		changed();
	}

	public void cancel(boolean confirmed) {
		thread();
		if (!confirmed || terminal()) { throw new IllegalStateException("Explicit cancellation is required for an active session"); }
		state = State.CANCELLED;
		changed();
	}

	public View view() {
		thread();
		return new View(sessionId, ownerId, worldId, dimension, plan == null ? null : plan.contentHash(), revision, state, pausedFrom, anchor, anchorConfirmed,
			plan == null ? null : plan.steps().get(cursor).id(), verified, lastVerdict, proofTick);
	}

	private State phase() { return state == State.NEEDS_FIX || state == State.NEEDS_MATERIALS ? retryState : state; }
	private boolean terminal() { return state == State.COMPLETED || state == State.CANCELLED; }
	private void changed() { revision++; proofRevision = -1; proofTick = -1; operationPending = false; }
	private void thread() { if (Thread.currentThread() != ownerThread) { throw new IllegalStateException("Session mutation/read requires its server owner thread"); } }
	private void require(State expected) { thread(); if (state != expected) { throw new IllegalStateException("Unexpected session state"); } }
	private Token token() { return new Token(sessionId, worldId, dimension, plan.contentHash(), revision, plan.steps().get(cursor).id()); }
	private boolean matches(Token token) { return token != null && token.equals(token()); }
}
