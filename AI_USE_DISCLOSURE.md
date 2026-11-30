# AI-Use Disclosure

Project 16: IPv4/IPv6 Address Planner. Group: Tania (24K-0713) and Sehla Razzak (24K-0575).

This is a draft. Each author must read their own section, correct anything that is not true, and fill in the bracketed parts. Check the course policy on AI use before submitting.

## Tool

Claude (Anthropic), used through the claude.ai chat interface.

## Sehla

Claude was used for the following:

- Explaining the project, VLSM, IPv6 prefix planning, OSPF, containerlab and netem, and preparing viva questions.
- Generating the starter project: JSON schemas, sample organizations and the first test suite.
- Writing the IPv6 allocator (`planner/ipv6_alloc.py`), the input and plan validators in `planner/validate.py`, and the lab tooling: the FRR and containerlab generator and its Jinja2 templates, host configuration, ping matrix, evidence collection, one-command lab run, the delay/loss experiment runner and the architecture document generator, together with their tests.
- Reviewing Tania's code and tests and finding problems (for example the flat allocation that prevented summarization, a test that passed for the wrong reason, and the comparison metric that hid the cost of site alignment).
- Drafting documentation: README, this disclosure, the technical report and the demo script.

What I did myself:

- [Fill in honestly: typed in or modified code, made decisions such as site-aligned allocation, wrote tests marked TODO, and so on.]
- Set up WSL2, Docker and containerlab, ran every lab deployment, ping matrix, evidence collection and delay/loss experiment on my own computer, and pushed the results.
- Diagnosed and reported the two deployment failures found in the first lab run (test hosts without addresses, IPv6 forwarding off) so they could be fixed.
- Read the generated code and results. [Confirm: I can explain each file.]

## Tania

[Tania: write 3 or 4 honest sentences. Say which tools you used, what for (explaining, writing code, tests, report text), and what you wrote, ran and checked yourself. If you used no AI, say so.]

## How AI output was checked

All code was run. The unit tests (Docker and sudo are faked in them) pass, and the generated plans were checked with the validators and by deploying them in containerlab, where every ping matrix passed. AI-written code was also tested against deliberately broken versions of itself to make sure the tests detect mistakes. Numbers in the report come from files saved in `evidence/` and from `comparison_report.csv`, not from AI text.

## Limits

AI could not run the lab for us. Every deployment, measurement and packet capture was produced by running the tool on our own computer.
