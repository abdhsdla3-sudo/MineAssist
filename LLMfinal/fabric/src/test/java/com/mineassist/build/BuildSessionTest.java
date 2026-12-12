package com.mineassist.build;

import java.util.List;
import java.util.UUID;
import com.mineassist.build.BuildSession.Kind;
import com.mineassist.build.BuildSession.State;
import com.mineassist.build.BuildSession.Verdict;

/** Synthetic state transitions only; not game/world verification evidence. */
public final class BuildSessionTest {
	public static void main(String[] args) throws Exception {
		var session = active();
		rejected(() -> session.next(100));
		var first = session.beginCheck();
		if (!session.applyCheck(first, Verdict.UNKNOWN, 100)) { throw new AssertionError("Current unknown result must be recorded"); }
		rejected(() -> session.next(100));
		var good = session.beginCheck();
		if (!session.applyCheck(good, Verdict.PASS, 100)) { throw new AssertionError("Current server result rejected"); }
		rejected(() -> session.next(102));
		good = session.beginCheck();
		session.applyCheck(good, Verdict.PASS, 103);
		session.next(103);
		rejected(() -> session.next(103));
		if (!session.view().stepId().equals("chest")) { throw new AssertionError("Next did not reach the next placement"); }
		session.applyCheck(session.beginCheck(), Verdict.PASS, 104);
		session.previous();
		if (!session.view().verifiedSteps().containsAll(List.of("preflight", "hopper", "chest")) || session.view().placementProofAtTick() != -1) {
			throw new AssertionError("Previous changes the cursor, not world/history, and invalidates fresh proof");
		}
		rejected(() -> session.next(104));
		try { session.view().verifiedSteps().clear(); throw new AssertionError("Mutable verification history exposed"); }
		catch (UnsupportedOperationException expected) { }

		var stale = active();
		var beforePause = stale.beginCheck();
		stale.pause();
		if (stale.applyCheck(beforePause, Verdict.PASS, 10)) { throw new AssertionError("Paused callback must be stale"); }
		rejected(() -> stale.resume(UUID.randomUUID(), "minecraft:overworld"));
		stale.resume(stale.view().worldId(), "minecraft:overworld");
		rejected(stale::beginCheck);
		stale.preflight(Verdict.FAIL);
		stale.preflight(Verdict.PASS);
		if (stale.view().state() != State.ACTIVE_STEP || stale.applyCheck(beforePause, Verdict.PASS, 11)) { throw new AssertionError("Resume must recheck and discard pre-resume callbacks"); }
		var current = stale.beginCheck();
		var foreign = new BuildSession.Token(current.sessionId(), UUID.randomUUID(), current.dimension(), current.contentHash(), current.revision(), current.stepId());
		if (stale.applyCheck(foreign, Verdict.PASS, 11)) { throw new AssertionError("Foreign world result accepted"); }
		stale.applyCheck(current, Verdict.FAIL, 11);
		stale.pause();
		stale.resume(stale.view().worldId(), "minecraft:overworld");
		stale.preflight(Verdict.FAIL);
		stale.preflight(Verdict.PASS);
		stale.applyCheck(stale.beginCheck(), Verdict.PASS, 12);
		stale.next(12);

		var operation = active();
		for (long tick : List.of(20L, 21L)) {
			operation.applyCheck(operation.beginCheck(), Verdict.PASS, tick);
			operation.next(tick);
		}
		if (operation.view().state() != State.COMMISSIONING) { throw new AssertionError("Placement must not complete an operating machine"); }
		var running = operation.beginOperation();
		rejected(operation::beginOperation);
		operation.applyOperation(running, Verdict.UNKNOWN);
		if (operation.view().state() == State.COMPLETED) { throw new AssertionError("Timeout/unknown must not complete commissioning"); }
		operation.applyOperation(operation.beginOperation(), Verdict.PASS);
		if (operation.view().state() != State.COMPLETED) { throw new AssertionError("Verified operating result did not complete the session"); }
		if (operation.applyOperation(running, Verdict.PASS)) { throw new AssertionError("Old commissioning result accepted"); }
		rejected(operation::pause);

		var cancelled = active();
		rejected(() -> cancelled.cancel(false));
		cancelled.cancel(true);
		if (cancelled.view().state() != State.CANCELLED) { throw new AssertionError("Confirmed cancellation missing"); }
		rejected(cancelled::beginCheck);

		var missing = new BuildSession(UUID.randomUUID(), UUID.randomUUID(), "minecraft:overworld");
		missing.select(plan());
		missing.materials(Verdict.FAIL);
		rejected(() -> missing.anchor(new BuildSession.Anchor(0, 64, 0, "north")));
		missing.materials(Verdict.PASS);
		rejected(missing::confirmAnchor);
		missing.anchor(new BuildSession.Anchor(0, 64, 0, "north"));
		missing.confirmAnchor();
		missing.pause();
		missing.resume(missing.view().worldId(), "minecraft:overworld");
		missing.preflight(Verdict.PASS);
		if (missing.view().state() != State.ACTIVE_STEP) { throw new AssertionError("Pausing preflight must not loop preflight forever"); }

		var guarded = active();
		var rejectedThread = new java.util.concurrent.atomic.AtomicBoolean();
		Thread worker = new Thread(() -> { try { guarded.pause(); } catch (IllegalStateException expected) { rejectedThread.set(true); } });
		worker.start(); worker.join(2000);
		if (!rejectedThread.get() || guarded.view().state() != State.ACTIVE_STEP) { throw new AssertionError("Background callbacks must return to the server thread"); }
	}

	private static BuildSession active() {
		var session = new BuildSession(UUID.randomUUID(), UUID.randomUUID(), "minecraft:overworld");
		session.select(plan());
		session.materials(Verdict.PASS);
		session.anchor(new BuildSession.Anchor(100, 64, -100, "north"));
		session.confirmAnchor();
		session.preflight(Verdict.PASS);
		return session;
	}

	private static BuildSession.PlanRef plan() {
		return new BuildSession.PlanRef("sha256:" + "0".repeat(64), List.of(
			new BuildSession.Step("preflight", Kind.ENVIRONMENT, List.of()),
			new BuildSession.Step("hopper", Kind.PLACE, List.of("preflight")),
			new BuildSession.Step("chest", Kind.PLACE, List.of("hopper")),
			new BuildSession.Step("commission", Kind.OPERATION, List.of("chest"))));
	}

	private static void rejected(Runnable action) {
		try { action.run(); }
		catch (IllegalStateException expected) { return; }
		throw new AssertionError("Invalid state transition accepted");
	}
}
