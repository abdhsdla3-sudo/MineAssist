package com.mineassist.dto;

import java.util.List;
import java.util.Set;

public record BuildCatalogDto(String status, int buildSchemaVersion, List<Summary> designs) {
	public BuildCatalogDto {
		if (!"ok".equals(status) || buildSchemaVersion != 1 || designs == null || designs.size() > 64 || designs.stream().anyMatch(java.util.Objects::isNull)) {
			throw new IllegalArgumentException("Invalid build catalog envelope");
		}
		designs = List.copyOf(designs);
	}

	public record Summary(String designId, int revision, String contentHash, String title, String edition, List<String> testedExactVersions, List<Material> materials) {
		public Summary {
			if (designId == null || designId.length() > 120 || !designId.matches("[a-z0-9_.-]+:[a-z0-9_][a-z0-9_./-]*") || designId.contains("..")
				|| revision < 1 || contentHash == null || !contentHash.matches("sha256:[0-9a-f]{64}") || title == null || title.isBlank() || title.length() > 400
				|| !"java".equals(edition) || testedExactVersions == null || testedExactVersions.size() > 32 || !testedExactVersions.contains("1.21.10")
				|| materials == null || materials.isEmpty() || materials.size() > 64 || materials.stream().anyMatch(java.util.Objects::isNull)
				|| materials.stream().map(Material::itemId).distinct().count() != materials.size()) {
				throw new IllegalArgumentException("Invalid verified design summary");
			}
			testedExactVersions = List.copyOf(testedExactVersions);
			materials = List.copyOf(materials);
		}
	}

	public record Material(String itemId, int count) {
		public Material {
			if (!Set.of("minecraft:chest", "minecraft:hopper", "minecraft:furnace").contains(itemId) || count < 1 || count > 64) {
				throw new IllegalArgumentException("Unsupported design material");
			}
		}
	}
}
