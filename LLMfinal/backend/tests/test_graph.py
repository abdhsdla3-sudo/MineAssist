from __future__ import annotations

import unittest

from mineassist_backend.graph import build_structure_graph
from mineassist_backend.parser import parse_request
from tests.fixtures import automatic_smelter_request, barrel_flow_request, engineering_request


class StructureGraphTest(unittest.TestCase):
    def test_barrel_connections_depend_on_hopper_not_barrel_facing(self) -> None:
        for above, edge_type in ((False, "HOPPER_PUSH"), (True, "HOPPER_PULL")):
            for facing in ("up", "down", "north", "south", "west", "east"):
                with self.subTest(above=above, facing=facing):
                    raw = barrel_flow_request(above=above)
                    raw["structure"]["structureBlocks"][1]["state"]["properties"]["facing"] = facing
                    graph = build_structure_graph(parse_request(raw).structure)
                    self.assertEqual(2, len(graph.nodes))
                    self.assertEqual([edge_type], [edge.edge_type for edge in graph.edges])

    def test_builds_automatic_smelter_flow(self) -> None:
        structure = parse_request(automatic_smelter_request()).structure
        self.assertIsNotNone(structure)
        graph = build_structure_graph(structure)

        self.assertEqual(5, len(graph.nodes))
        self.assertEqual(
            {
                ("0,2,0", "0,1,0"),
                ("0,1,0", "0,0,0"),
                ("0,0,0", "0,-1,0"),
                ("0,-1,0", "0,-2,0"),
            },
            {(edge.source, edge.target) for edge in graph.edges},
        )

    def test_does_not_invent_missing_connections(self) -> None:
        structure = parse_request(engineering_request()).structure
        self.assertIsNotNone(structure)
        graph = build_structure_graph(structure)
        self.assertEqual(1, len(graph.nodes))
        self.assertEqual((), graph.edges)
