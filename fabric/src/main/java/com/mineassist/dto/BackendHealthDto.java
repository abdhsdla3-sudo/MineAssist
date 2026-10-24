package com.mineassist.dto;

public record BackendHealthDto(
	String status,
	String service,
	String version,
	int apiVersion,
	BackendLlmStatusDto llm,
	ManagedBackendDto managed
) {
	public BackendHealthDto(String status, String service, String version, int apiVersion, BackendLlmStatusDto llm) {
		this(status, service, version, apiVersion, llm, null);
	}
	public BackendHealthDto {
		if (!"ok".equals(status) || !"mineassist-backend".equals(service)
			|| version == null || version.isBlank() || version.length() > 100 || apiVersion != 1) {
			throw new IllegalArgumentException("Invalid backend health response");
		}
	}
}
