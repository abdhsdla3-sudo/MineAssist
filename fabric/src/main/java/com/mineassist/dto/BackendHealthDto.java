package com.mineassist.dto;

public record BackendHealthDto(
	String status,
	String service,
	String version,
	int apiVersion,
	BackendLlmStatusDto llm
) {
	public BackendHealthDto {
		if (!"ok".equals(status) || !"mineassist-backend".equals(service)
			|| version == null || version.isBlank() || version.length() > 100 || apiVersion != 1) {
			throw new IllegalArgumentException("Invalid backend health response");
		}
	}
}
