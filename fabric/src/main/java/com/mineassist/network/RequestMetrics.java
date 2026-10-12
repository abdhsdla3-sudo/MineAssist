package com.mineassist.network;

public record RequestMetrics(double contextMs, double serializationMs, double scanMs, int scannedBlocks, int relevantBlocks, int skippedBlocks) {
}
