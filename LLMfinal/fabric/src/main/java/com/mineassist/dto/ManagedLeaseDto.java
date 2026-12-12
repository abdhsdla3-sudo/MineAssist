package com.mineassist.dto;

public record ManagedLeaseDto(String status) {
	public ManagedLeaseDto {
		if (!"ok".equals(status)) {
			throw new IllegalArgumentException("Invalid managed lease response");
		}
	}
}
