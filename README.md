# IPv4/IPv6 Address Planner: VLSM Allocation with Simulator-Verified Configurations

Computer Networks project 16. Group: Tania (24K-0713) and Sehla Razzak (24K-0575).

A Python tool that takes site requirements (hosts per subnet, growth %) plus one IPv4 block and one IPv6 /48, and produces a complete addressing plan: IPv4 VLSM subnets (largest first, one aligned block per site so each site can be summarized as one route), nibble-aligned IPv6 (/52 per site, /64 per LAN and link), overlap and validity checks, FRR router configurations from Jinja2 templates, and a containerlab topology. The generated network is deployed in containerlab and verified with an all-pairs ping matrix over IPv4 and IPv6, routing tables, traceroutes, packet captures and delay/loss experiments.

Documents in this repository: [`Project_Proposal.pdf`](Project_Proposal.pdf), [`ARCHITECTURE.md`](ARCHITECTURE.md) (topology, subnets, IPs, ports, devices and flows for all four organizations), [`AI_USE_DISCLOSURE.md`](AI_USE_DISCLOSURE.md), `packet_capture_evidence/`, and the technical report.

## What is in the repository

| Path | Contents |
|---|---|
| `planner/` | The tool. `allocator.py` (IPv4 and IPv6 plan), `vlsm.py` (sizing), `ipv6_alloc.py`, `validate.py` (schema and semantic checks, overlap detection), `compare.py` (fixed vs VLSM, summarization, timing), `configgen.py` and `templates/` (FRR configs and topology from Jinja2), `labsetup.py`, `pingmatrix.py`, `evidence.py`, `runlab.py`, `impair.py` (delay/loss experiments), `architecture.py`, `cli.py` |
| `data/` | Four sample organizations: `org_small` (3 LANs), `org_medium` (6), `org_large` (10), `org_sample_15` (4 sites, 15 subnets) |
| `schemas/` | JSON Schemas for the input and for the plan |
| `tests/` | Unit tests. Docker, sudo and waiting are faked, so they run anywhere |
| `evidence/` | Saved lab results: `<org>/` (flat allocation), `<org>_aligned/` (site-aligned), `small_impairment/` (delay/loss runs, summary, captures) |
| `packet_capture_evidence/` | `.pcapng` captures and annotated screenshots |

## Setup (Linux, or WSL2 on Windows)

The planner itself needs only Python. The lab needs Linux with Docker and containerlab. Versions used: Ubuntu 24.04 (WSL2), Python 3.12, Docker (`docker.io`), containerlab 0.83.0, FRR image `quay.io/frrouting/frr:10.2.1`, host image `ghcr.io/hellt/network-multitool`.

    sudo apt update
    sudo apt install -y python3-pip python3-venv docker.io wireshark-common
    sudo usermod -aG docker $USER        # then close and reopen the terminal
    sudo service docker start
    curl -sL https://get.containerlab.dev | sudo bash
    git clone <this repository>
    cd Address_Planner
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

On WSL2, keep the repository inside the Linux home folder (not `/mnt/c` or `/mnt/d`), because bind-mounting files from the Windows drive can fail.

## Quick start (no Docker needed)

    python3 -m unittest discover -s tests                                  # all tests
    python3 -m planner.cli validate --input data/org_small.json            # check an input file
    python3 -m planner.cli allocate --input data/org_small.json --out plan.json
    python3 -m planner.cli render   --plan plan.json --out build           # FRR configs + containerlab topology
    python3 -m planner.cli report   --out comparison_report.csv            # fixed vs VLSM, summarization, timing
    python3 -m planner.architecture                                        # regenerate ARCHITECTURE.md

To plan your own network, copy a file from `data/`, change `ipv4_block`, `ipv6_prefix`, the sites, their LANs (`hosts`, `growth_pct`) and the `links`, and run the same commands. Everything network-specific comes from the input file.

## Run the lab (one command per organization)

    sudo -v                                                    # cache the sudo password first
    python3 -m planner.cli runlab --input data/org_small.json

This validates and allocates, renders the configs, deploys the lab, gives the test hosts their addresses, waits 60 s for OSPF, runs the ping matrix (one retry if anything fails), saves routing tables, OSPF neighbours and traceroutes to `evidence/small/`, and destroys the lab (also on failure). A run takes about 2 minutes. Use `--name` to choose the output folder, `--wait` to change the OSPF wait and `--keep` to leave the lab running.

The same steps one at a time: `render`, `sudo containerlab deploy -t <out>/topology.clab.yml`, `configure`, `pingmatrix`, `evidence`, `sudo containerlab destroy -t <out>/topology.clab.yml --cleanup`.

## Delay and loss experiments

    sudo -v
    python3 -m planner.cli impair --input data/org_small.json --check      # first time: does netem work here?
    python3 -m planner.cli impair --input data/org_small.json

Conditions from the proposal, applied per direction on both routers of the first router-to-router link with `tc netem`: C1 0 ms / 0 %, C2 50 ms / 2 %, C3 100 ms / 5 %. Each condition runs 3 times; every run sends 100 ICMP echo requests (0.2 s apart) from a host behind one router to a host behind the other, over IPv4 and IPv6. The first run of each condition is also captured with `tcpdump`. Takes about 8 minutes. Output: `evidence/small_impairment/`.

## Results

**Reachability** (ping matrix, every host to every other host, IPv4 and IPv6). All runs passed on the first attempt, with both the flat and the site-aligned allocation:

| Organization | Routers | LANs | Pings | Pass rate |
|---|---|---|---|---|
| Small | 2 | 3 | 12 | 100 % |
| Medium | 3 | 6 | 60 | 100 % |
| Large | 4 | 10 | 180 | 100 % |
| Brief sample | 4 | 12 | 264 | 100 % |

**Delay and loss** (small organization, 3 runs of 100 pings per condition and family; mean and sample standard deviation):

| Condition | Family | Expected RTT (ms) | Mean RTT (ms) | RTT stdev | Expected loss (%) | Mean loss (%) | Loss stdev |
|---|---|---|---|---|---|---|---|
| C1 | IPv4 | 0 | 0.10 | 0.00 | 0.00 | 0.00 | 0.00 |
| C1 | IPv6 | 0 | 0.08 | 0.01 | 0.00 | 0.00 | 0.00 |
| C2 | IPv4 | 100 | 103.34 | 0.67 | 3.96 | 3.00 | 1.00 |
| C2 | IPv6 | 100 | 102.63 | 0.84 | 3.96 | 5.33 | 2.08 |
| C3 | IPv4 | 200 | 202.75 | 1.35 | 9.75 | 9.67 | 1.15 |
| C3 | IPv6 | 200 | 203.48 | 1.13 | 9.75 | 9.33 | 2.52 |

The expected round-trip time is twice the per-direction delay, because every ping crosses the impaired link twice. The expected loss is 1 - (1 - p)^2 for the same reason. Measured RTT is within about 3 ms of the expected value, and measured loss agrees with the expected value within sampling error (300 pings per cell). The packet captures show the reply arriving about 100 ms (C2) and 200 ms (C3) after each request.

**Address utilization and route summarization** are generated by `python3 -m planner.cli report` into `comparison_report.csv`: needed hosts divided by allocated addresses for fixed-length subnetting, flat VLSM and site-aligned VLSM, and the number of routes before and after per-site summarization. Site alignment costs address space (reserved site blocks are rounded up to powers of two) and in exchange each site can be advertised as one route. See the technical report for the numbers and their definitions.

## Design decisions

1. IPv4 sizing uses integer arithmetic for growth (`math.ceil(100 * 1.1)` is 111 in floating point; the right answer is 110).
2. Subnets are placed largest first so every block starts on a multiple of its own size. Each site gets one block (the next power of two above the sum of its LANs), placed largest first in the organization's block; all links come from one links block as /30s.
3. IPv6: one nibble-aligned /52 per site (first site `...:1000::/52`, second `...:2000::/52`), links in `...:f000::/52`, nibble 0 reserved, at most 14 sites; every LAN and link is a /64.
4. Routing is OSPFv2 and OSPFv3 in a single area; LAN-facing interfaces are passive, router links are point-to-point.
5. Each LAN has one test host. Hosts are addressed after deployment by `configure`, because containerlab's own `exec` ran before the cables were attached in our first deployment.

## Limitations

- The lab uses a single OSPF area, so it does not summarize by itself. The "routes after summarization" figure is computed from the plan and was not measured on a router.
- The impairment experiment uses 3 runs of 100 pings per condition on one link of the small topology, so the standard deviation is a rough figure. Everything runs on one laptop, so un-impaired RTTs are far smaller than on a real network.
- netem worked on WSL2 in our environment. A kernel without the netem scheduler needs a different Linux setup.
- The image tags in `planner/configgen.py` are the ones we tested; change them with `--frr-image` and `--host-image` if they are unavailable.

## Troubleshooting

- `docker: permission denied` after installing: close and reopen the terminal, or run `wsl --shutdown` and reopen.
- `containerlab deploy` name conflict: a lab with that name is still up. Run `sudo containerlab destroy --all --cleanup`.
- Ping matrix below 100 % right after deploy: OSPF has not converged. Wait 30 seconds and rerun `pingmatrix`; `runlab` already retries once.
- A long command split across two lines when pasted: paste each command on one line.

## Team and AI use

Tania: VLSM sizing, IPv4 allocator and site-aligned allocation, IPv4 plan checks, fixed vs VLSM comparison, summarization analysis, metrics and CSV, Wireshark analysis.
Sehla: IPv6 allocation, input and IPv6 plan validation, FRR and containerlab generation, lab tooling (ping matrix, evidence, run-lab, delay/loss runner), experiments, architecture document.

AI assistance is described in [`AI_USE_DISCLOSURE.md`](AI_USE_DISCLOSURE.md).
