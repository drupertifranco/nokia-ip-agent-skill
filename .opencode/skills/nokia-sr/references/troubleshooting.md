# Troubleshooting playbook

When the user reports a problem on a Nokia SR device, walk the tree
**symptom → subsystem → first commands → interpretation**. Each leaf points
to the feature recipe (`references/recipes/`) and the corpus manual
(`corpus-index.md`) for deep-dive.

## Decision tree (top-level)

| Symptom | Likely subsystem | First 3 commands to run | Recipe / corpus |
|---|---|---|---|
| BGP session is `Idle` / `Active` | BGP / TCP / RPKI | `show router bgp neighbor`, `show router bgp summary`, `show router route-table` | `recipes/bgp.md`; Unicast Routing Protocols Guide |
| OSPF neighbor stuck in `Exstart` / `Exchange` / `Loading` | OSPF / MTU | `show router ospf neighbor`, `show router ospf interface`, `show port` (compare MTU) | Unicast Routing Protocols Guide |
| VPRN route not in RIB | VPRN / import policy / RT mismatch | `show router <vprn-id> bgp neighbor`, `show router <vprn-id> route-table`, `show router <vprn-id> bgp routes` | `recipes/l3-services.md`; Layer 3 Services Guide |
| VPLS / EVPN MAC not learned on a spoke | L2 service / SDP / BPDU | `show service id <sid> fdb-detail`, `show service id <sid> sdp`, `show log log-id 99` (recent) | Layer 2 Services and EVPN Guide |
| MPLS LSP stays `down` | MPLS / IGP / RSVP | `show router mpls lsp`, `show router rsvp session`, `show router ospf neighbor` (IGP up?) | MPLS Guide |
| LAG member down, bundle `not operating` | LACP / port | `show lag <lag-id> detail`, `show lag <lag-id> port`, `show port` (member state) | `recipes/interfaces.md` |
| BFD session flapping | BFD / IGP hello / interface | `show router bfd session`, `show router ospf neighbor detail`, `show port` (errors?) | OAM and Diagnostics Guide |
| QoS: voice traffic dropped, queues starving | QoS policy / SAP | `show service id <sid> sap <sap-id> ingress scheduler-hierarchy`, `show qos scheduler-hierarchy`, `show port` (congestion) | Quality of Service Guide |
| `commit` fails on MD-CLI | validation / dependency | `commit validate` (or `commit check`), then `info` to inspect the candidate | `references/sros/operate.md` |
| `commit validate` passes but traffic doesn't flow | candidate not committed, or wrong context | `candidate commit` (or `commit now`), then re-check `info from running` | `references/sros/operate.md` |
| High latency / loss on a path | transport / congestion | `oam twamp-light ...`, `show port <port> detail` (errors/drops), `show router interface` (utilization) | OAM and Diagnostics Guide |
| Log full of `tmnx.*` alarms | log filter / event | `show log log-id 99` (most recent), grep `Log_Events_Guide_26.3.R1.md` for the event ID | Log Events Guide |
| Device won't accept NETCONF edits | configuration-mode is `classic` | `show system management-interface` → look for `configuration-mode` (must be `mixed` or `model-driven`) | `references/sros/operate.md` |

## Per-subsystem "first 3 commands" — detail

### BGP (IPv4 and IPv6)

```
show router bgp neighbor <ip>                          # session state, last event, timers
show router bgp summary                                # all peers at a glance, prefix counts
show router route-table bgp-views                      # what's actually being advertised/received
```

Interpreting:
- State `Idle` → no TCP; check `neighbor <ip> { peer-as ... }` and reachability.
- State `Active` → TCP not completing; check ACL, MD5, neighbor IP typo.
- State `Established` but no routes → policy is dropping them. Check `import` / `export` policy.
- `Holdtime` flapping → remote is resetting; check `show log log-id 99` for `BGP-5-ADJCHANGE`.

### OSPF

```
show router ospf neighbor
show router ospf interface
show router ospf database router lsdb
```

- Stuck in `Exstart` / `Exchange` → MTU mismatch on the link. Compare `show port <port>` MTU on both ends.
- Stuck in `Attempt` (NBMA) → neighbor statement missing on one side.
- LSDB has no external LSAs → redistribution broken; check `export-policy` under `ospf`.

### L3 services (VPRN / IES)

```
show router <vprn-id> interface
show router <vprn-id> bgp neighbor
show router <vprn-id> route-table
```

- Interface down → check `interface "..." create` (VPRN interfaces need explicit `create` in SROS).
- BGP up but no routes → route-target mismatch between PEs. Compare `vrf-target` (SROS) / `route-target` (SRL).
- Routes in `Loc-RIB` but not in `route-table` → `resolve` is failing; check next-hop reachability in the base instance.

### L2 services (VPLS / EVPN / EPIPE)

```
show service id <sid> sdp
show service id <sid> fdb-detail
show service id <sid> spoke-sdp  (or "pbb" / "evpn" depending on type)
```

- `SDP down` → check far-end `sdp <id> { far-end <ip> }`, MPLS LSP path.
- No MACs on a spoke → spoke-sdp is down OR spoke-sdp is up but the service is `sap-only` with no `spoke-sdp` bound.
- EVPN: `show service id <sid> bgp-evpn` (SRL) / `show service id <sid> bgp` (SROS) → look for the EVI route.

### MPLS LSPs

```
show router mpls lsp
show router mpls lsp <name> path detail
show router rsvp session
```

- `down` with no `PathErr` → IGP doesn't know the tail. Check `show router ospf neighbor` on the head.
- `PathErr: no route` → FEC has no route in `rtm`. Check `show router route-table <prefix>`.
- Flapping every ~30 s → RSVP refresh / IGP flapping; check BFD/IGP logs.

### LAG / MC-LAG

```
show lag <lag-id> detail
show lag <lag-id> port
show port <port> detail
```

- `not operating` → fewer active ports than `buddies` (lacp) / `weight` threshold. Add members or change `mode`.
- One port `disabled` → far-end is not sending LACP; check the peer switch.
- `MC-LAG: standby` on one PE → peer PE unreachable on the inter-chassis link (ICL).

### OAM / SAA / BFD

```
oam twamp-light { ... }                               # on-demand measurement
show router bfd session
show saa <test-id> results
```

## Pattern: "command failed but I don't know why"

1. Read the **error** verbatim — usually tells you the missing leaf or invalid value.
2. `commit validate` (SROS) / `commit validate` (SRL) to get a structured explanation.
3. `info` of the candidate to see the diff.
4. Cross-reference the path against the YANG model for your version (`ensure-yang.sh` first, then `pyang` on the relevant module).
5. Check `Log_Events_Guide_26.3.R1.md` for the event ID (each Nokia log event is documented with cause + action).

## When the user gives you a config snippet and asks "is this right?"

1. Detect NOS (SROS vs SRL) from syntax.
2. Pin version (look for `# ti-mos` banner or `info from state system information version`).
3. Run `ensure-yang.sh <nos> <version>` if not already cached.
4. Use `pyang` or `yanglint` to validate the leaf names and types.
5. Cross-check against the recipe for the feature.
6. Answer with: (a) what's correct, (b) what's missing, (c) what's wrong, with line refs to the recipe / YANG.
