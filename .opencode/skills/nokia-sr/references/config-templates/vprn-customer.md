# VPRN customer (L3VPN per-customer)

Use to create a single VPRN (SR OS) or a single routed `network-instance`
type `ip-vrf` (SR Linux) for one customer: with a CE-facing interface,
eBGP to the CE, and a route-target for inter-PE signaling.

For L2 services (VPLS / EVPN / EPIPE) see the L2 Services and EVPN Guide.
For multi-VPRN route-leak, see the L3 services recipe.

## Variables

| Var | Meaning | Example |
|---|---|---|
| `{{vprn_id}}` | SROS service-id | `1001` |
| `{{vprn_name}}` | SROS customer / SRL network-instance name | `customer-a` |
| `{{vrf_target}}` | Route-target (extended or 2-octet ASN:NN) | `target:65000:1001` |
| `{{rd}}` | Route-distinguisher | `65000:1001` |
| `{{ce_interface}}` | SROS port / sub-if name; SRL port+subif | `port 1/1/1` or `ethernet-1/1.0` |
| `{{ce_ip}}` | CE-facing IP on the PE | `10.10.0.1/30` |
| `{{ce_ip_ip_part}}` | Same, IP only | `10.10.0.1` |
| `{{ce_remote_ip}}` | IP on the CE side of the link | `10.10.0.2` |
| `{{customer_as}}` | CE's AS (for eBGP inside the VPRN) | `65010` |
| `{{local_as}}` | PE's AS (used as the VPRN's BGP AS) | `65000` |
| `{{router_id}}` | PE's router-id inside the VPRN | `10.0.0.1` |
| `{{vrf_import}}` | (optional) Import policy name | `customer-a-in` |
| `{{vrf_export}}` | (optional) Export policy name | `customer-a-out` |

Apply only the optional ones the user supplied; do not invent values.

## SR OS (MD-CLI)

```md-cli
edit-config
    configure service
        customer {{vprn_id}} name "{{vprn_name}}" create
        vprn {{vprn_id}} customer {{vprn_id}} create
            description "{{vprn_name}}"
            autonomous-system {{local_as}}
            router-id {{router_id}}
            route-distinguisher {{rd}}
            vrf-target {{vrf_target}}
            interface "to-{{vprn_name}}-ce" create
                address {{ce_ip}}
                sap {{ce_interface}} create
                exit
            exit
            bgp
                group "ce-peers"
                    peer-as {{customer_as}}
                    neighbor {{ce_remote_ip}}
                        description "{{vprn_name}} CE"
                        # Optional:
                        # import policy "{{vrf_import}}"
                        # export policy "{{vrf_export}}"
                    exit
                exit
            exit
        exit
    exit
commit
```

Notes:
- The `customer` block is mandatory in SROS VPRN — first line is a
  declaration under `configure service`, second is the link to the
  VPRN itself.
- Use the `service` syntax to create the customer; the alternative
  `service vpls` / `service vprn` short forms are deprecated.
- If the CE uses static routes instead of BGP, replace the `bgp { ... }`
  block with `static-routes { route 0.0.0.0/0 next-hop {{ce_remote_ip}} }`.

## SR Linux (`sr_cli`)

```bash
enter candidate private

# 1. Create the routed network-instance (L3VPN)
set / network-instance name {{vprn_name}} type ip-vrf admin-state enable
set / network-instance name {{vprn_name}} description "{{vprn_name}} VPRN"
set / network-instance name {{vprn_name}} router-id {{router_id}}
set / network-instance name {{vprn_name}} autonomous-system {{local_as}}
set / network-instance name {{vprn_name}} route-distinguisher {{rd}}
set / network-instance name {{vprn_name}} vrf-target {{vrf_target}}
# (SRL uses community-style RT — verify the exact format against the YANG:
#  srl_nokia-bgp-vpn:route-target)

# 2. Create the CE-facing sub-interface and attach it
set / interface ethernet-1/{{ce_port}} subinterface {{ce_subif_id}} admin-state enable
set / interface ethernet-1/{{ce_port}} subinterface {{ce_subif_id}} ipv4 address {{ce_ip}}
set / network-instance name {{vprn_name}} interface ethernet-1/{{ce_port}}.{{ce_subif_id}}

# 3. Configure BGP to the CE
set / network-instance name {{vprn_name}} protocols bgp group "ce-peers" peer-as {{customer_as}}
set / network-instance name {{vprn_name}} protocols bgp neighbor {{ce_remote_ip}} peer-group "ce-peers"
set / network-instance name {{vprn_name}} protocols bgp neighbor {{ce_remote_ip}} peer-as {{customer_as}}
# Optional:
# set / network-instance name {{vprn_name}} protocols bgp neighbor {{ce_remote_ip}} import-policy "{{vrf_import}}"
# set / network-instance name {{vprn_name}} protocols bgp neighbor {{ce_remote_ip}} export-policy "{{vrf_export}}"

commit now
```

Notes:
- SRL does not have a separate "service" context like SROS — the
  `network-instance` IS the VRF.
- SRL's vrf-target syntax may require the fully-qualified
  `target:<asn>:<nn>` or `<asn>:<nn>` form depending on version — verify
  against the YANG for the pinned version.

## Verification

### SR OS
```
show service id {{vprn_id}} interface
show service id {{vprn_id}} bgp neighbor
show service id {{vprn_id}} route-table
```

### SR Linux
```
info from state network-instance {{vprn_name}} interfaces
info from state network-instance {{vprn_name}} protocols bgp neighbor {{ce_remote_ip}}
info from state network-instance {{vprn_name}} route-table
```

## Related

- `recipes/l3-services.md` — VPRN / IES / route-leak playbook.
- `recipes/bgp.md` — BGP feature reference.
- `references/troubleshooting.md` — "L3 services" first-3-commands.
- `references/corpus-index.md` — which manual to read for more variants.
