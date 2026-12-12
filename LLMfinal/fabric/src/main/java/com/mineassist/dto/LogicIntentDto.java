package com.mineassist.dto;

import java.util.Set;

public record LogicIntentDto(String status, String goal, String interpretation, String clarifyingQuestion, String llmStatus) {
	public LogicIntentDto {
		if (!"ok".equals(status) || goal == null || !Set.of("AND", "OR", "NOT", "UNKNOWN").contains(goal)
			|| interpretation == null || interpretation.isBlank() || interpretation.length() > 400
			|| clarifyingQuestion == null || clarifyingQuestion.length() > 400
			|| llmStatus == null || !Set.of("generated", "disabled", "unavailable").contains(llmStatus)
			|| !goal.equals("UNKNOWN") && !llmStatus.equals("generated")) {
			throw new IllegalArgumentException("Invalid model intent response");
		}
	}
}
