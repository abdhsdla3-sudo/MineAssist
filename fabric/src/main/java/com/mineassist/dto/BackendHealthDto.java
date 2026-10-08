package com.mineassist.dto;

public record BackendHealthDto(
	String status,
	String service,
	String version,
	int apiVersion
) {
}
