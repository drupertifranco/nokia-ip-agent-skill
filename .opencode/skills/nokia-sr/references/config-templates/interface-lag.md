# Link Aggregation Group (LAG) — single chassis

Use to bundle 2+ physical ports on a single node into a LAG (LACP).
For Multi-Chassis LAG (active-active across two PEs), see the Interfaces
recipe and the L2 Services and EVPN Guide.

## Variables

| Var | Meaning | Example |
|---|---|---|
| `{{lag_id}}` | SROS lag-id; SRL interface name | `1` or `lag1` |
| `{{lag_description}}` | Free text | `to-leaf-1` |
| `{{port_speed}}` | Per-port speed (optional) | `100` (Gbps) or `25` |
| `{{port_count}}` | Number of member ports | `2` |
| `{{member_ports}}` | List of ports | `1/1/1`, `1/1/2` |
| `{{mode}}` | SROS lacp mode | `active` (SROS default: lacp `active`) |
| `{{lacp_timeout}}` | SROS / SRL LACP timeout | `fast` (1s) or `slow` (30s) |
| `{{min_links}}` | Min active members (optional) | `1` (default 1) |
| `{{mtu}}` | MTU on the bundle | `9212` |

Apply only the optional ones the user supplied; do not invent values.

## SR OS (MD-CLI)

```md-cli
edit-config
    configure
        # 1. Configure the member ports
        port 1/1/1
            description "{{lag_description}} member 1"
            admin-state enable
            ethernet
                mtu {{mtu}}
                # speed: leave default (auto) or set explicitly:
                # speed {{port_speed}}
            exit
        exit
        port 1/1/2
            description "{{lag_description}} member 2"
            admin-state enable
            ethernet
                mtu {{mtu}}
            exit
        exit

        # 2. Create the LAG
        lag "{{lag_id}}" create
            description "{{lag_description}}"
            admin-state enable
            # Mode: static (no LACP) or lacp
            mode lacp
            lacp
                mode {{mode}}                  # active | passive
                timeout {{lacp_timeout}}       # fast | slow
                # Optional: minimum active members
                # min-active-members {{min_links}}
            exit
            # 3. Add ports as members
            port 1/1/1
                priority 1
            exit
            port 1/1/2
                priority 1
            exit
        exit
    exit
commit
```

Notes:
- The LAG is referenced in higher layers by its `lag-id` (a number) or
  `lag "1"` (a name). When used as a SAP it appears as
  `lag-1:<sap-id>`.
- SROS default `lacp mode` is `active`. To interoperate with a passive
  peer, set `mode passive` here.

## SR Linux (`sr_cli`)

```bash
enter candidate private

# 1. Configure member ports (SRL uses ethernet-1/<slot>/<port>)
set / interface ethernet-1/1/1 description "{{lag_description}} member 1"
set / interface ethernet-1/1/1 admin-state enable
set / interface ethernet-1/1/1 mtu {{mtu}}

set / interface ethernet-1/1/2 description "{{lag_description}} member 2"
set / interface ethernet-1/1/2 admin-state enable
set / interface ethernet-1/1/2 mtu {{mtu}}

# 2. Create the LAG (aggregate)
set / interface {{lag_id}} type aggregation admin-state enable
set / interface {{lag_id}} description "{{lag_description}}"
set / interface {{lag_id}} mtu {{mtu}}
set / interface {{lag_id}} lag lacp-mode {{mode}}                  # active | passive
set / interface {{lag_id}} lag lacp-timeout {{lacp_timeout}}      # fast | slow
# Optional: minimum active members
# set / interface {{lag_id}} lag min-links {{min_links}}

# 3. Add the members
set / interface {{lag_id}} aggregate-id ethernet-1/1/1
set / interface {{lag_id}} aggregate-id ethernet-1/1/2

commit now
```

Notes:
- SRL's `lag` interface name (e.g. `lag1`) is what higher layers
  reference.
- Adding a port to an aggregation is done from the LAG side via
  `aggregate-id`, not from the port side.

## Verification

### SR OS
```
show port 1/1/1 detail
show port 1/1/2 detail
show lag {{lag_id}} detail
show lag {{lag_id}} port
```

A healthy LAG shows:
- Each member: `Link Up: yes`, `LACP Active: yes`.
- `Port Count` = `{{port_count}}`, `Oper State: up`.

### SR Linux
```
info from state interface ethernet-1/1/1
info from state interface ethernet-1/1/2
info from state interface {{lag_id}}
```

A healthy LAG shows:
- Members: `oper-state up`, `lacp activity active` (or `passive` per
  config), `lacp timeout fast` (or `slow` per config).
- `{{lag_id}}`: `oper-state up`, members listed.

## Related

- `recipes/interfaces.md` — Interfaces / LAG / MC-LAG recipe.
- `references/troubleshooting.md` — "LAG / MC-LAG" first-3-commands.
- `references/corpus-index.md` — Interface Configuration Guide and its
  `*_Adv_Config_Guide_*` complements for deeper variants.
