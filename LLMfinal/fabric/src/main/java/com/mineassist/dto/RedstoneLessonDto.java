package com.mineassist.dto;

import java.util.List;

/** Player-confirmed goal and measured observations from one wiring revision. */
public record RedstoneLessonDto(String goal, BlockPositionDto inputA, BlockPositionDto inputB,
	BlockPositionDto output, List<Observation> observations, List<Probe> probes) {
	public RedstoneLessonDto {
		observations = List.copyOf(observations);
		probes = probes == null ? List.of() : List.copyOf(probes);
	}
	public record Observation(boolean a, boolean b, boolean output) { }
	/** Explicit air/support observations. Missing cells are unknown, never inferred air. */
	public record Probe(BlockPositionDto position, String blockId, boolean conductor, int neighborSignal) { }
}
