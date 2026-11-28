"""Generate ARCHITECTURE.md (topology, devices, ports, subnets, IPs, communication flows) from the planner's own plans.

    python3 -m planner.architecture                                  # all four sample organizations -> ARCHITECTURE.md
    python3 -m planner.architecture --inputs data/org_small.json --out docs.md

Because it is generated from the same allocator and generator the lab uses, the document cannot drift from what is deployed.
"""
import argparse
import re
from collections import deque
from pathlib import Path

from planner.allocator import allocate
from planner.configgen import build_model
from planner.validate import load_json

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUTS = ["org_small.json", "org_medium.json", "org_large.json", "org_sample_15.json"]


def _id(text):
    """A safe Mermaid node id."""
    return re.sub(r"[^A-Za-z0-9]", "_", text)


def _site_of_subnet(plan):
    return {s["id"]: s["site"] for s in plan["subnets"]}


def router_graph(plan):
    """{router: {neighbour router: (link subnet id, router's interface on it, neighbour's interface on it)}}"""
    by_link = {}
    for router in plan["routers"]:
        for iface in router["interfaces"]:
            by_link.setdefault(iface["subnet_id"], []).append((router["name"], iface))
    kinds = {s["id"]: s["type"] for s in plan["subnets"]}
    graph = {r["name"]: {} for r in plan["routers"]}
    for sid, ends in by_link.items():
        if kinds[sid] == "link" and len(ends) == 2:
            (a, ia), (b, ib) = ends
            graph[a][b] = (sid, ia, ib)
            graph[b][a] = (sid, ib, ia)
    return graph


def router_path(graph, start, goal):
    """Shortest router-to-router path (list of router names) by breadth-first search."""
    previous = {start: None}
    queue = deque([start])
    while queue:
        current = queue.popleft()
        if current == goal:
            break
        for other in graph[current]:
            if other not in previous:
                previous[other] = current
                queue.append(other)
    path, node = [], goal
    while node is not None:
        path.append(node)
        node = previous[node]
    return path[::-1]


def expected_trace(plan, model):
    """The path from the first site's first host to the last site's first host, in traceroute terms.

    Each hop is the address that answers: the router interface that faces the sender."""
    site_of = _site_of_subnet(plan)
    first = {}
    for host in model["hosts"]:
        first.setdefault(site_of[host["subnet_id"]], host)
    hosts = list(first.values())
    src, dst = hosts[0], hosts[-1]
    router_of_site = {r["site"]: r["name"] for r in plan["routers"]}
    path = router_path(router_graph(plan), router_of_site[site_of[src["subnet_id"]]],
                       router_of_site[site_of[dst["subnet_id"]]])
    graph = router_graph(plan)
    hops = [(path[0], src["gw4"], src["gw6"])]
    for previous, current in zip(path, path[1:]):
        _, _, iface_on_current = graph[previous][current]
        hops.append((current, iface_on_current["ipv4"], iface_on_current["ipv6"]))
    return src, dst, hops


def mermaid(plan, model):
    """A Mermaid flowchart: routers, test hosts, and every cable with its interface and IPv4 address."""
    site_of = _site_of_subnet(plan)
    lines = ["```mermaid", "graph LR"]
    for site in dict.fromkeys(r["site"] for r in plan["routers"]):
        lines.append(f'  subgraph S_{_id(site)}["Site {site}"]')
        for router in plan["routers"]:
            if router["site"] == site:
                lines.append(f'    {_id(router["name"])}(["{router["name"]}<br/>router"])')
        for host in model["hosts"]:
            if site_of[host["subnet_id"]] == site:
                lines.append(f'    {_id(host["name"])}["{host["name"]}<br/>{host["ipv4"]}"]')
        lines.append("  end")
    iface_of = {}
    for router in plan["routers"]:
        for iface in router["interfaces"]:
            iface_of.setdefault(iface["subnet_id"], []).append((router["name"], iface))
    kinds = {s["id"]: s["type"] for s in plan["subnets"]}
    cidr = {s["id"]: s["ipv4_cidr"] for s in plan["subnets"]}
    for sid, ends in iface_of.items():
        if kinds[sid] == "lan":
            router, iface = ends[0]
            host = next(h for h in model["hosts"] if h["subnet_id"] == sid)
            lines.append(f'  {_id(router)} ---|"{iface["name"]} {iface["ipv4"]} ({cidr[sid]})"| {_id(host["name"])}')
        else:
            (ra, ia), (rb, ib) = ends
            lines.append(f'  {_id(ra)} ===|"{ia["name"]} {ia["ipv4"]} to {ib["name"]} {ib["ipv4"]} ({cidr[sid]})"| {_id(rb)}')
    lines.append("```")
    return "\n".join(lines)


def _table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(out)


def organization_section(name, plan, level="##"):
    model = build_model(plan)
    subnet = {s["id"]: s for s in plan["subnets"]}
    n_links = len([s for s in plan["subnets"] if s["type"] == "link"])
    out = [f"{level} {plan['organization']}", "",
           f"Input file: `data/org_{name}.json`. IPv4 block `{plan['ipv4_block']}`, IPv6 prefix `{plan['ipv6_prefix']}`, "
           f"{len(plan['routers'])} routers, {len(model['hosts'])} LANs and {n_links} router-to-router link{'s' if n_links != 1 else ''}.", "",
           f"{level}# Topology", "", mermaid(plan, model), "",
           "Thick lines are router-to-router links, thin lines are LAN cables to the test host of that LAN.", ""]

    rows = []
    for router in plan["routers"]:
        for iface in router["interfaces"]:
            sub = subnet[iface["subnet_id"]]
            peer = ("test host " + next(h["name"] for h in model["hosts"] if h["subnet_id"] == sub["id"])
                    if sub["type"] == "lan" else
                    next(f"{r['name']}:{i['name']}" for r in plan["routers"] for i in r["interfaces"]
                         if i["subnet_id"] == sub["id"] and r["name"] != router["name"]))
            ospf = "passive (no neighbour)" if sub["type"] == "lan" else "point-to-point"
            rows.append((router["name"], router["site"], iface["name"], peer, f"{iface['ipv4']}/{sub['ipv4_prefixlen']}",
                         f"{iface['ipv6']}/64", ospf))
    out += [f"{level}# Devices and ports", "",
            "Ports are the router interfaces (`ethN`). ICMP and OSPF do not use TCP/UDP port numbers: OSPF runs directly over IP "
            "(protocol 89) and ICMP/ICMPv6 carry the ping tests. `eth0` of every container is containerlab's management network "
            "(Docker bridge `172.20.20.0/24`) and is not part of the plan.", "",
            _table(["Router", "Site", "Port", "Connected to", "IPv4", "IPv6", "OSPF mode"], rows), ""]

    out += [f"{level}# Test hosts", "",
            _table(["Host", "LAN", "IPv4", "IPv6", "Default gateway (IPv4)", "Default gateway (IPv6)"],
                   [(h["name"], h["subnet_id"], h["ipv4_cidr"], h["ipv6_cidr"], h["gw4"], h["gw6"]) for h in model["hosts"]]), ""]

    out += [f"{level}# Subnets", "",
            _table(["Subnet", "Site", "Type", "Hosts requested", "Growth %", "Hosts needed", "IPv4", "Usable", "IPv6"],
                   [(s["id"], s["site"], s["type"], s["hosts_requested"], s["growth_pct"], s["hosts_required"],
                     s["ipv4_cidr"], s["ipv4_usable"], s["ipv6_cidr"]) for s in plan["subnets"]]), ""]

    blocks = [(f"IPv4 site block", site, cidr) for site, cidr in plan.get("ipv4_sites", {}).items()]
    if "ipv4_link_block" in plan:
        blocks.append(("IPv4 links block", "all links", plan["ipv4_link_block"]))
    blocks += [("IPv6 site /52", site, cidr) for site, cidr in plan["ipv6_sites"].items()]
    blocks.append(("IPv6 links /52", "all links", plan["ipv6_link_block"]))
    out += [f"{level}# Address blocks (what makes route summarization possible)", "",
            _table(["Block", "Owner", "Prefix"], blocks), ""]

    src, dst, hops = expected_trace(plan, model)
    out += [f"{level}# Communication flows", "",
            "1. **OSPFv2 and OSPFv3** (single area 0): the two routers on every link exchange hellos on the link interface "
            "(multicast `224.0.0.5` / `ff02::5`), form an adjacency and flood the connected networks. LAN-facing interfaces are "
            "passive, so no OSPF packets are sent towards the hosts.",
            "2. **Reachability test (ping matrix):** every test host sends ICMP echo requests to every other test host over IPv4 and "
            f"IPv6 ({len(model['hosts'])} x {len(model['hosts']) - 1} x 2 = {len(model['hosts']) * (len(model['hosts']) - 1) * 2} tests). "
            "A packet leaves the host to its default gateway (the router interface on its LAN), is routed hop by hop, and the reply "
            "takes the reverse path.", "",
            f"3. **Example path, {src['name']} to {dst['name']}** (what `traceroute` shows: the address that answers at each hop):", "",
            _table(["Hop", "Device", "IPv4 that answers", "IPv6 that answers"],
                   [(i, r, a, b) for i, (r, a, b) in enumerate(hops, start=1)] +
                   [(len(hops) + 1, dst["name"], dst["ipv4"], dst["ipv6"])]), ""]
    return "\n".join(out)


def build_document(inputs, data_dir=None):
    data_dir = Path(data_dir) if data_dir else ROOT / "data"
    head = ["# Architecture and Addressing Plan", "",
            "Generated by `python3 -m planner.architecture` from the same plans the lab deploys. "
            "Every address below is produced by the allocator (`planner/allocator.py`), so this document matches the router "
            "configurations that `python3 -m planner.cli render` writes.", "",
            "**Address plan rules.** Each organization gets one IPv4 block and one IPv6 /48. IPv4: every subnet is sized from "
            "hosts plus growth (VLSM), each site gets one aligned block (so it can be summarized as one route), and all "
            "router-to-router links come from one links block as /30s. IPv6: each site gets a nibble-aligned /52 "
            "(`...:1000::/52` for the first site, `...:2000::/52` for the second, and so on), the links share `...:f000::/52`, "
            "and every LAN and link is a /64. Routers use the first address of each subnet (`.1`, `::1`); test hosts use the next free one.", "",
            "**Contents**", ""]
    sections = []
    for filename in inputs:
        path = Path(filename)
        path = path if path.exists() else data_dir / path.name
        name = path.stem.replace("org_", "")
        plan = allocate(load_json(path))
        title = plan["organization"]
        head.append(f"- [{title}](#{re.sub(r'[^a-z0-9 -]', '', title.lower()).replace(' ', '-')})")
        sections.append(organization_section(name, plan))
    return "\n".join(head) + "\n\n" + "\n\n".join(sections) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="planner.architecture")
    parser.add_argument("--inputs", nargs="+", default=DEFAULT_INPUTS)
    parser.add_argument("--out", default="ARCHITECTURE.md")
    args = parser.parse_args(argv)
    Path(args.out).write_text(build_document(args.inputs), encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
