package com.mineassist.dto;

public record BackendTimingsDto(double graphMs, double rulesMs, double retrievalMs, double llmMs, double backendTotalMs) {
	public BackendTimingsDto {
		for (double value : new double[]{graphMs, rulesMs, retrievalMs, llmMs, backendTotalMs}) {
			if (!Double.isFinite(value) || value < 0) {
				throw new IllegalArgumentException("Invalid backend timing");
			}
		}
	}
}
