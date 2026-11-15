package com.mineassist.dto;

import java.util.List;

/** Player-confirmed goal and measured observations from one wiring revision. */
public record RedstoneLessonDto(String goal, BlockPositionDto inputA, BlockPositionDto inputB,
	BlockPositionDto output, List<Observation> observations) {
	public RedstoneLessonDto { observations = List.copyOf(observations); }
	public record Observation(boolean a, boolean b, boolean output) { }
}
