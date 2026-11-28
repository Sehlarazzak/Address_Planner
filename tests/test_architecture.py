"""Tests for planner/architecture.py."""
import unittest

from tests.helpers import DATA
from planner.allocator import allocate
from planner.architecture import (build_document, expected_trace, mermaid, organization_section, router_graph,
                                  router_path)
from planner.configgen import build_model
from planner.validate import load_json


def plan_of(name):
    return allocate(load_json(DATA / f"org_{name}.json"))


class TestGraph(unittest.TestCase):
    def test_hub_and_spoke_graph(self):
        graph = router_graph(plan_of("medium"))
        self.assertEqual(sorted(graph["R1"]), ["R2", "R3"])          # HQ router is the hub
        self.assertEqual(sorted(graph["R2"]), ["R1"])

    def test_branch_to_branch_goes_through_the_hub(self):
        self.assertEqual(router_path(router_graph(plan_of("medium")), "R2", "R3"), ["R2", "R1", "R3"])

    def test_expected_trace_matches_the_lab_traceroute_shape(self):
        # The medium lab traceroute (Branch1 to Branch2) showed: gateway, hub, far router, destination.
        plan = plan_of("medium")
        src, dst, hops = expected_trace(plan, build_model(plan))
        self.assertEqual([h[0] for h in hops], ["R1", "R3"])         # first host (HQ) to last site's host (Branch2)
        self.assertEqual(hops[0][1], src["gw4"])


class TestDocument(unittest.TestCase):
    def test_mermaid_has_every_router_host_and_cable(self):
        plan = plan_of("small")
        model = build_model(plan)
        text = mermaid(plan, model)
        self.assertTrue(text.startswith("```mermaid") and text.endswith("```"))
        for router in plan["routers"]:
            self.assertIn(router["name"], text)
        for host in model["hosts"]:
            self.assertIn(host["name"], text)
        cables = [l for l in text.splitlines() if "---|" in l or "===|" in l]
        self.assertEqual(len(cables), len(model["links"]))

    def test_section_lists_every_subnet_address_and_interface(self):
        plan = plan_of("large")
        text = organization_section("large", plan)
        for sub in plan["subnets"]:
            self.assertIn(sub["ipv4_cidr"], text)
            self.assertIn(sub["ipv6_cidr"], text)
        for router in plan["routers"]:
            for iface in router["interfaces"]:
                self.assertIn(iface["ipv4"], text)
        for heading in ("Topology", "Devices and ports", "Test hosts", "Subnets", "Communication flows"):
            self.assertIn(heading, text)

    def test_document_covers_all_four_organizations_and_is_deterministic(self):
        first = build_document(["org_small.json", "org_medium.json", "org_large.json", "org_sample_15.json"])
        second = build_document(["org_small.json", "org_medium.json", "org_large.json", "org_sample_15.json"])
        self.assertEqual(first, second)
        self.assertEqual(first.count("```mermaid"), 4)


if __name__ == "__main__":
    unittest.main()
