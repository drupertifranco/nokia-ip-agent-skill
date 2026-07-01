# BGP customer peering (eBGP, single peer)

Use to configure a single eBGP peering toward a customer or upstream.
For route-reflectors, MP-BGP, or VPRN-internal BGP, see the BGP recipe
(`recipes/bgp.md`) and the VPRN recipe (`recipes/l3-services.md`).

## Variables

| Var | Meaning | Example |
|---|---|---|
| `{{local_as}}` | Local autonomous system | `65000` |
| `{{remote_as}}` | Customer's AS | `65001` |
| `{{neighbor_ip}}` | Peer's IP on the link | `10.0.0.2` |
| `{{local_ip}}` | This router's IP on the link | `10.0.0.1/30` |
| `{{neighbor_description}}` | Free text, shows in `show` | `AS65001-CustomerA` |
| `{{import_policy}}` | (optional) Policy to apply on import | `customer-a-in` |
| `{{export_policy}}` | (optional) Policy to apply on export | `customer-a-out` |
| `{{password}}` | (optional) MD5 auth | `Secret!` |

Apply only the optional ones the user supplied; do not invent values.

## SR OS (MD-CLI)

```md-cli
edit-config
    configure router "Base"
        interface "{{local_interface_name}}"
            address {{local_ip}}
            port {{local_port}}
            no shutdown
        exit
        autonomous-system {{local_as}}
        router-id {{router_id}}
        bgp
            group "customer-peers"
                peer-as {{remote_as}}
                neighbor {{neighbor_ip}}
                    description "{{neighbor_description}}"
                    import policy "{{import_policy}}"
                    export policy "{{export_policy}}"
                    local-address {{local_ip_ip_part}}
                    # Optional MD5 auth (SROS uses ttl-security or md5):
                    # authentication-key "{{password}}"    hash/hash2
                    # family ipv4
                exit
            exit
        exit
    exit
commit
```

Notes:
- `local-address` is the IP only (no prefix length), taken from
  `{{local_ip}}` minus the `/N`.
- For MD5 auth, SROS expects either a clear key (which is hashed on
  commit) or a pre-hashed key. Prefer the clear key in the diff and let
  the user decide.
- Add `family ipv6` for IPv6 BGP under the same `neighbor` block if the
  customer exchanges v6.

## SR Linux (`sr_cli`)

```bash
enter candidate private

# 1. Create / set the interface (assume sub-if on a physical port)
set / interface ethernet-1/{{local_port_number}} subinterface {{subif_id}}
set / interface ethernet-1/{{local_port_number}} subinterface {{subif_id}} admin-state enable
set / interface ethernet-1/{{local_port_number}} subinterface {{subif_id}} ipv4 address {{local_ip}}

# 2. Attach it to the default network-instance (or to a VPRN's NI — see recipe)
set / network-instance default interface ethernet-1/{{local_port_number}}.{{subif_id}}

# 3. Configure BGP
set / network-instance default protocols bgp autonomous-system {{local_as}}
set / network-instance default protocols bgp router-id {{router_id}}
set / network-instance default protocols bgp group "customer-peers"
set / network-instance default protocols bgp group "customer-peers" peer-as {{remote_as}}
set / network-instance default protocols bgp group "customer-peers" description "{{neighbor_description}}"
set / network-instance default protocols bgp neighbor {{neighbor_ip}}
set / network-instance default protocols bgp neighbor {{neighbor_ip}} peer-group "customer-peers"
set / network-instance default protocols bgp neighbor {{neighbor_ip}} peer-as {{remote_as}}
# Optional auth:
# set / network-instance default protocols bgp neighbor {{neighbor_ip}} authentication-key "{{password}}"

commit now
```

Notes:
- SRL uses `set` under candidate, no nested braces.
- `peer-group` on the neighbor is required in SRL to inherit the group's
  peer-as / timers / family.
- For v6, add `set / network-instance default protocols bgp neighbor
  {{neighbor_ip}} ipv6-unicast admin-state enable` (and a matching
  `family ipv6 unicast` on the group).

## Verification

After committing on both ends:

### SR OS
```
show router bgp summary
show router bgp neighbor {{neighbor_ip}}
show router route-table bgp-views
```

### SR Linux
```
info from state network-instance default protocols bgp neighbor {{neighbor_ip}}
show network-instance default protocols bgp neighbor {{neighbor_ip}} received-routes
show network-instance default protocols bgp neighbor {{neighbor_ip}} advertised-routes
```

Expected: `Established` (SROS) / `session-state established` (SRL) and
prefix counts matching the customer's policy.

## Related

- `recipes/bgp.md` — full BGP feature walk-through.
- `references/troubleshooting.md` — "BGP (IPv4 and IPv6)" for the
  first-3-commands pattern when the session doesn't come up.
- `references/corpus-index.md` — which manual to read for more
  command-syntax variants.
