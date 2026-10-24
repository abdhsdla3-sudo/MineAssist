package com.mineassist.dto;

import java.util.UUID;

public record ManagedBackendDto(String instanceId, int leaseProtocolVersion) {
	public ManagedBackendDto {
		UUID.fromString(instanceId);
		if (leaseProtocolVersion < 1) {
			throw new IllegalArgumentException("Invalid managed lease protocol");
		}
	}
}
