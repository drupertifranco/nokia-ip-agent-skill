# L3 services (VPRN, IES) — recipe

Use for any Layer-3 service: VPRN (L3VPN per-customer routing instance),
IES (IP-VPN-less; provider-managed interfaces in the base instance),
or inter-vrf route-leaking.

## Prerequisites

1. **Detect NOS** (SROS vs SRL). SROS VPRN and SRL "network-instance" are
   conceptual peers but the syntax differs a lot.
2. **Pin software version**, ensure YANG (`ensure-yang.sh`).
3. **For multi-vendor VPRN / L3VPN**: confirm route-distinguisher / route-target
   scheme (RFC 4364 8-octet vs 4-octet ASN:NN).
4. **Pick the right manual**: `MANUALS/Layer_3_Services_Guide_IES_and_VPRN_26.3.R1.md`
   is primary; for deep-dive CLI add `*_Adv_Config_Guide_for_{MD,Classic}_CLI.md`.

## Walk-through

1. Decide the **service type**:
   - **VPRN** — per-customer VRF, isolated RIB, MP-BGP for inter-PE signaling.
   - **IES** — provider-managed interfaces in the base instance, no VRF
     isolation; used for transit / peering / direct-customer "look like part
     of the SP backbone".
   - **Route-leak** — VPRN ↔ base, VPRN ↔ VPRN (with `vrf-target` /
     `vrf-import` / `vrf-export`).
2. Sketch the service-id / service-name, RD, RT.
3. List the **interfaces / SAPs / sub-interfaces** that belong to the service.
4. Plan the **routing** inside the service (static, OSPF, ISIS, BGP to
   customer) — see the `bgp.md` recipe for the BGP part.
5. Apply the **checklist below** before showing the diff.
6. Include **verification commands** per service.

## Config checklist

- [ ] `service-id` is unique on the node and stable across renumbering.
- [ ] `customer` is set (mandatory in SROS VPRN; informational).
- [ ] `description` on the service.
- [ ] `vrf-target` (SROS) / `route-target` (SRL) is consistent across PEs that
      need to share routes.
- [ ] `autonomous-system` is set when the service runs eBGP/iBGP internally.
- [ ] Each interface has `create` (SROS) and is in the right subcontext
      (SRL: `interface <X> { admin-state enable }` under the network-instance).
- [ ] SAPs / sub-interfaces are bound to the right encapsulation (q-tag /
      QinQ / port).
- [ ] `routing-protocols` (or BGP/OSPF under the service) has its own RD
      derivation if needed.
- [ ] For route-leak: explicit `vrf-import` / `vrf-export` policy on the
      SROS side, `route-leak` block on the SRL side.
- [ ] For Internet egress: `default-route` in the right RT to control which
      VPRNs see it.

## Verification (per-NOS)

### SR OS (MD-CLI)

```
show service id <sid> interface
show service id <sid> bgp neighbor                # if BGP is inside the VPRN
show service id <sid> route-table
show service id <sid> vrf-target                 # verify the RT is in the RT list
```

A healthy VPRN shows:
- Interfaces up (`Up` in `show service id <sid> interface`).
- BGP peers in `Established` if BGP is used.
- `route-table` populated with expected prefixes.

### SR Linux (`sr_cli`)

```
info from state network-instance <name> interfaces
info from state network-instance <name> protocols bgp neighbor <ip>
info from state network-instance <name> route-table
show network-instance <name> route-table <prefix> route-detail
```

A healthy network-instance shows:
- `oper-state up` interfaces.
- BGP peers in `session-state established`.
- `route-table` with the expected prefixes, each pointing to a valid
  next-hop.

## Common failure modes

| Symptom | Likely cause | Where to look |
|---|---|---|
| VPRN interface is `Down` | Encapsulation mismatch, port not in the service, no `create` (SROS) | `show service id <sid> interface`; `show port`; check the `service { sap ... }` binding |
| BGP up but no inter-PE routes | RT mismatch between PEs; RD not unique; MP-BGP not enabled in the `group` | `show service id <sid> vrf-target`; compare `vrf-target` on both PEs; check `family vpn-ipv4` |
| Routes in the service but traffic blackholes | Next-hop unreachable in the base instance; `resolve` failing | `show router route-table` for the NH; ensure the NH (loopback, port-IP) is in the base `route-table` |
| IES interfaces flap | Physical / LAG issue; check `show port` and `show lag` | `show log log-id 99` for `tPort.* down` |
| Route-leak doesn't work | One side of the policy missing; RT not in the import list | `show service id <sid> vrf-target`; `show router policy-test` with a leaked prefix |

## Cross-references

- **Templates**: `config-templates/vprn-customer.md` (single-customer VPRN).
- **Troubleshooting**: `references/troubleshooting.md` — "L3 services"
  section.
- **BGP inside the service**: `recipes/bgp.md`.
- **Interfaces / SAPs**: `recipes/interfaces.md`.
- **YANG**: `nokia-conf-services.yang` (SROS), `srl_nokia-services.yang`
  (SRL).
- **Operations**: `references/sros/operate.md` for `info` / `commit`
  workflow.
