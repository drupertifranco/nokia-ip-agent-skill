# Interfaces / LAG / MC-LAG — recipe

Use for any physical or logical port config: standalone ports, Link
Aggregation Groups (LAG / LACP), Multi-Chassis LAG (MC-LAG) for
dual-homing, QinQ encapsulation, IRB (integrated routing bridge)
for routed sub-interfaces.

## Prerequisites

1. **Detect NOS** (SROS vs SRL). SROS uses `port` / `lag` / `mc-lag`; SRL
   uses `interface` with subif dot-notation (`ethernet-1/1.0`).
2. **Pin software version**, ensure YANG (`ensure-yang.sh`).
3. **For LAG**: confirm the chassis/port count on both ends (LACP `active`
   vs `passive`, `mode` static vs dynamic, max-bundles).
4. **For MC-LAG**: confirm the inter-chassis link (ICL) is in place and the
   peer PE is reachable. MC-LAG needs SROS 21.x+ and SR Linux 22.x+.
5. **Primary manual**: `MANUALS/Interface_Configuration_Guide_26.3.R1.md`;
   for deep CLI add `*_Adv_Config_Guide_for_{MD,Classic}_CLI.md`.

## Walk-through

1. Decide the **port type**: standalone, LAG member, MC-LAG member.
2. For LAG: pick LACP `mode` (`active-active` for LACP on both sides,
   `active-passive` for "I ask, peer doesn't").
3. For QinQ: decide the outer tag (service delimiting) and inner tags
   (per-customer / per-service).
4. For routed sub-interfaces (SROS: `interface "intf.sub"`; SRL:
   `ethernet-1/1.0` with `vlan-id`): pick the encapsulation and IP
   addressing.
5. Apply the **checklist below**.
6. Include **verification commands**.

## Config checklist

- [ ] `description` on the port (and on the LAG).
- [ ] `mtu` matches on both ends (default 9212 / 1500; **MTU mismatch is the
      #1 cause of `Exstart`/`Exchange` stuck in OSPF**).
- [ ] For LAG: `admin-state enable`, `mode` consistent, `lacp` `mode` /
      `transmit-interval` / `timeout` consistent.
- [ ] For LAG: `hash` (SROS) / `lacp-xmit-interval` etc. consistent with the
      peer's expectation.
- [ ] For MC-LAG: `mc-lag` block has `peer <ip>` reachable, `domain-id`
      matches, `keep-alive` and `hold-on-neighbor-failure` set sensibly.
- [ ] For QinQ: outer tag range allocated, inner range planned, sap
      `encapsulation` matches.
- [ ] For sub-interfaces: parent port is `up` and not in another LAG
      conflicting.
- [ ] For IRB: the bridge-domain / VPLS has the sub-if as a SAP (SROS) or
      the sub-if is a routed port (SRL `routed` type).
- [ ] `connector-type` (SRL) / `crc-monitor` (SROS) and physical-layer
      settings consistent with the optics/cable.

## Verification (per-NOS)

### SR OS (MD-CLI)

```
show port <port> detail
show lag <lag-id> detail
show lag <lag-id> port
show mc-lag <mc-lag-id> detail
show mc-lag <mc-lag-id> peer
```

A healthy LAG shows `Admin State: up`, `Oper State: up`, `Port Count` ≥
`buddies`, and `LACP` entries for every member with `Rx/Tx` state active.
A healthy MC-LAG shows `MC-LAG Peer State: up` and a populated `peer`
section with `Last Update` recent.

### SR Linux (`sr_cli`)

```
info from state interface ethernet-1/<x>
info from state interface ethernet-1/<x> aggregate-id            # if in a LAG
info from state interface lag1
info from state interface lag1 member                            # if MC-LAG
```

A healthy LAG shows `oper-state up`, member ports `oper-state up` and
`lacp` `activity active` / `timeout fast` per the design.

## Common failure modes

| Symptom | Likely cause | Where to look |
|---|---|---|
| LAG `not operating` | Fewer active members than required by `buddies` (SROS) or by min-link threshold; or peer not LACP-active | `show lag <lag-id> detail`; check `port-threshold`; check peer LACP mode |
| LAG member `disabled` | Peer not sending LACP; speed/duplex mismatch; optics error | `show port <port>`; check `Oper State`, CRC counters; check peer side |
| MC-LAG in `standby` | Peer PE unreachable on ICL; `keep-alive` failing | `show mc-lag <mc-lag-id> peer`; check ICL interface; check `mc-lag peer <ip> keep-alive` |
| QinQ frames dropped | Outer tag not in the configured range; encapsulation mismatch | `show service id <sid> sap <sap>`; `show port <port> encap`; packet capture on the wire |
| Sub-interface up but no traffic | MTU mismatch (often 1500 vs 9000); VLAN id typo on one end | `show port <port>`; `show router interface <sub-if>` |
| IRB / sub-if `Down` after adding to VPLS | Bridge-domain not yet created, or the sub-if was created in the wrong context | `show service id <sid> sap`; `show bridge-port` (SRL) |

## Cross-references

- **Templates**: `config-templates/interface-lag.md` (basic LAG config).
- **L3 services using these interfaces**: `recipes/l3-services.md`.
- **Troubleshooting**: `references/troubleshooting.md` — "LAG / MC-LAG"
  section.
- **YANG**: `nokia-conf-port.yang` (SROS), `srl_nokia-interfaces.yang`
  (SRL).
- **Operations**: `references/sros/operate.md` for the candidate / commit
  workflow; remember to `compare` before `commit`.
