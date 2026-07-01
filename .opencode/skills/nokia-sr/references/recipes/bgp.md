# BGP — recipe

Use for any task touching BGP: eBGP peering, iBGP full-mesh, route reflectors,
MP-BGP (VPNv4/v6, EVPN, flow-spec), confederations, communities, route
filtering, GR / NSR.

## Prerequisites

1. **Detect NOS** (SROS vs SRL) — see `references/global/detecting-nos.md`.
2. **Pin software version** — e.g. `25.10.R4` (SROS) or `25.10.3` (SRL).
3. **Ensure YANG models for that version are local**:
   ```bash
   "$SKILL_ROOT/scripts/ensure-yang.sh" <nos> <version>
   ```
4. **Pick the right manual from `corpus-index.md`** — primary is
   `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md`; for deep-dive
   CLI examples add the matching `*_Adv_Config_Guide_for_{MD,Classic}_CLI.md`.

## Walk-through

1. Read the BGP overview chapter (one or two pages) in the primary manual.
2. Identify the feature family (eBGP / iBGP / RR / MP-BGP) from the user's
   question.
3. Pull the **config recipe** from the appropriate MD-CLI vs Classic CLI
   guide; for command syntax use `MD-CLI_Command_Reference_Guide` /
   `Classic_CLI_Command_Reference_Guide` (or `find-topic.sh "BGP <feature>"`).
4. Sketch the diff the user is asking for. Apply the **checklist below**
   before showing it.
5. Always include the **verification commands** so the user can confirm it
   took.

## Config checklist (apply before showing the diff)

- [ ] `autonomous-system` matches the rest of the AS.
- [ ] `router-id` is unique, IPv4-format, and stable (don't pick a peer's IP).
- [ ] Each `neighbor` has `peer-as` (or is in a `group` that has it).
- [ ] `description` on the neighbor.
- [ ] `import` and `export` policies either explicit or `none` (never implicit).
- [ ] For iBGP: `next-hop-self` or appropriate policy (don't re-advertise
      EBGP-learned NH into IBGP unchanged unless intentional).
- [ ] For eBGP: `multihop` if not directly connected; `local-address` if
      loopback is the source.
- [ ] Timers (`keepalive`, `hold-time`) match the peer — defaults are
      10/30s; SRL defaults differ; check both sides.
- [ ] Auth (MD5 / TCP-AO / IPSec) consistent with peer.
- [ ] For RR clients: `cluster-id` set, `client-reflector` on the group.
- [ ] For VPNv4 / EVPN: `family ipv4 vpn`, `family evpn` etc. enabled in
      `group` AND on the neighbor.
- [ ] GR / NSR: `graceful-restart` enabled if the peer supports it; BFD
      configured if low-convergence is needed.

## Verification (per-NOS)

### SR OS (MD-CLI)

```
show router bgp summary
show router bgp neighbor <ip>
show router bgp routes
show router policy-test <policy> prefix <prefix>  # if a policy is in question
```

A healthy peer shows `State: Established`, `Up Time` non-zero, and
`Recv. Prefixes` matching what the peer advertises.

### SR Linux (`sr_cli`)

```
info from state network-instance default protocols bgp neighbor <ip>
show network-instance default protocols bgp neighbor <ip> received-routes
show network-instance default protocols bgp neighbor <ip> advertised-routes
```

A healthy peer shows `session-state established`, `last-established-time`
recent after a reset, and prefix counts in `received-routes` /
`advertised-routes`.

## Common failure modes

| Symptom | Likely cause | Where to look |
|---|---|---|
| Session stuck in `Active` | TCP not completing: ACL, MD5, neighbor IP typo, MTU | `show router bgp neighbor` (`Last Event` / `Last Error`); packet capture on the wire |
| Session flaps every ~30s | Hold-time mismatch, BFD timer mismatch, link blip | Hold-time on both sides; BFD config; `show log log-id 99` for `BGP-5-ADJCHANGE` |
| Established but no routes | Policy dropping them; wrong `family`; RT mismatch (for VPN) | `show router policy-test`; check `family` on the group; for VPN compare `vrf-target` on both PEs |
| Only some routes exchanged | Import/export policy too narrow; community filter wrong | `show router policy-test` with a sample prefix; trace policy step by step |
| `Hold Time` keeps resetting | Peer not receiving our keepalives; reverse-path filtering; asymmetric path | `show router bgp neighbor` (`Recv. Prefixes` stuck at 0); check `local-address` matches the peer's `neighbor` statement |

## Cross-references

- **Templates**: `config-templates/bgp-customer-peering.md` (eBGP, single
  peer), `config-templates/bgp-route-reflector.md` (planned, not in MVP).
- **Troubleshooting**: `references/troubleshooting.md` — "BGP (IPv4 and
  IPv6)" section for the per-subsystem first-3-commands list.
- **YANG**: `nokia-conf-aaa.yang` (rare for BGP), `nokia-conf-bgp.yang`
  (SROS), `srl_nokia-bgp.yang` (SRL).
- **Operations**: `references/sros/operate.md` for MD-CLI candidate / commit
  workflow; for `compare` / `md-compare` before committing.
