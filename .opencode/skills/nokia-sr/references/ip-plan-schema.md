# IP Plan schema — expected format

The IP Plan is a spreadsheet (`.xlsx` or `.csv`) that lists every IP
interface, subnet, loopback, and BGP peer for the project.  The
`scripts/parse-ip-plan.py` reads it and produces structured JSON.

## Supported columns

The parser auto-detects column meanings from header keywords (English and
Spanish).  Use `--map KEY=COL` to override.

| Key | Expects | Example |
|---|---|---|
| `device` | Router hostname | `PE-1`, `CE-A`, `7750-01` |
| `interface` | Port / sub-interface name | `1/1/c1`, `ethernet-1/1.0`, `system` |
| `ip` | Address with or without /N | `10.0.1.1/30`, `10.255.0.1` |
| `prefix` | Prefix length (used if IP lacks /N) | `30`, `32`, `24` |
| `vlan` | VLAN ID (integer) | `100`, `200` |
| `description` | Free text | `PE-1_to_CE-A`, `Link a Cliente A` |
| `vrf` | VPRN / network-instance | `Customer-A`, `Base` |
| `asn_local` | Local AS number | `65000` |
| `asn_remote` | Peer / remote AS number | `65010` |
| `peer_ip` | BGP neighbor IP | `10.0.1.2` |
| `loopback` | Flag that this row is a loopback | `yes`, `true`, `x` |
| `subnet` | Subnet / network address | `10.0.0.0/24` |
| `site` | Location / site name | `BuenosAires`, `Santiago` |

Rows whose `interface` is named `system`, `loopback`, or `lo` are
auto-classified as loopbacks even without a `loopback` flag column.

## Output JSON structure

```
{
  "subnets": [ { "name", "network", "prefix", "vlan", "site" } ],
  "loopbacks": [ { "device", "interface", "address", "vrf" } ],
  "interfaces": [ { "device", "interface", "ip", "vlan",
                     "description", "vrf", "peer_ip" } ],
  "bgp_peers": [ { "device", "peer_ip", "local_as", "remote_as",
                    "interface", "description", "vrf" } ],
  "vlans": [ { "vlan_id", "name", "subnet", "site" } ],
  "_meta": { "source", "rows", "interfaces", ... }
}
```

## Usage

```bash
# Auto-detect columns
python3 "$SKILL_ROOT/scripts/parse-ip-plan.py" ip-plan.xlsx --pretty

# Explicit mapping (Spanish headers)
python3 "$SKILL_ROOT/scripts/parse-ip-plan.py" ip-plan.csv \
  --map "device=Equipo" --map "ip=IP" --map "interface=Interfaz" \
  --map "asn_local=AS_Local" --map "asn_remote=AS_Remoto" \
  --map "peer_ip=IP_Vecino" --map "vlan=VLAN" --map "vrf=VRF" \
  --pretty

# Write to file
python3 "$SKILL_ROOT/scripts/parse-ip-plan.py" ip-plan.xlsx \
  --output parsed-vars.json

# List recognised column keys
python3 "$SKILL_ROOT/scripts/parse-ip-plan.py" --list-keys
```

## See also

- `scripts/parse-ip-plan.py` — the parser
- `config-templates/` — consumes the parsed JSON variable names
