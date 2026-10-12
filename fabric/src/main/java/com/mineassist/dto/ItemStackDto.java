package com.mineassist.dto;

public record ItemStackDto(
	String id,
	String displayName,
	int count,
	int maxStackSize,
	int damage,
	int maxDamage
) {
	public boolean isEmpty() {
		return count == 0;
	}

	public int remainingDurability() {
		return Math.max(0, maxDamage - damage);
	}
}
