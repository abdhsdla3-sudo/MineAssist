package com.mineassist.dto;

public record BackendRouteDto(String status, String mode, String sensorProfile) {
	public BackendRouteDto {
		if (!"ok".equals(status) || !("basic".equals(mode) && "player".equals(sensorProfile)
			|| "engineering".equals(mode) && "player_structure".equals(sensorProfile))) {
			throw new IllegalArgumentException("Invalid intent route");
		}
	}
}
