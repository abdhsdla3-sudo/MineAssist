package com.mineassist.dto;

import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;

public record BlockStateDto(
	String blockId,
	Map<String, String> properties
) {
	public BlockStateDto {
		properties = Collections.unmodifiableMap(new TreeMap<>(properties));
	}
}
