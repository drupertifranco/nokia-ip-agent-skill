# HLD / LLD validation rules

## What HLD typically contains

- IP addressing scheme (supernets, summarisation blocks)
- AS number ranges for each site/region
- Routing protocol design (IGP, BGP, route reflection)
- Service types and their RT/RD allocation scheme
- High-availability design (MC-LAG, redundant PEs)
- QoS / traffic-engineered paths
- MTU values per network segment

## What LLD typically contains

- Per-device interface IPs and subnets
- Specific BGP peer IPs and their AS numbers
- VPRN / network-instance definitions with RD/RT
- VLAN-to-service mappings
- Protocol parameters (timers, metrics, policies)
- Port-channel / LAG member assignments

## Validation rules (applied by `scripts/validate-design.py`)

| Rule | Severity | Description |
|---|---|---|
| LLD subnet within HLD supernet | warning | Every /30, /31, or /29 in the LLD must fall inside a /24 or larger block defined in the HLD |
| LLD ASN within HLD range | warning | AS numbers used in the LLD should be a subset of the AS ranges declared in the HLD |
| Subnet overlap | error | No two subnets may overlap |
| Duplicate IP | error | No IP address may be assigned to two different interfaces |
| VLAN cross-device | warning | A VLAN ID used on multiple devices is usually intentional but should be reviewed |
| BGP peer in wrong subnet | warning | The peer IP must be in the same /30 or /31 as the local IP |
| ASN match | error | Local AS and remote AS must be different for eBGP |
| RT/RD uniqueness | warning | Every VPRN should have a unique Route Target and Route Distinguisher |
| MTU consistency | info | Mismatch between interface MTUs on the same link |
| Missing verification | warning | MOP-T should include `show` / `info from state` commands |
| Missing rollback | warning | MOP-T should include a rollback plan |
| Missing variables | error | Generated config has unfilled `{{variables}}` |

## Usage

```bash
# Validate IP Plan + MOP-T + generated config
python3 "$SKILL_ROOT/scripts/validate-design.py" \
  --ip-plan parsed-ipplan.json \
  --mopt parsed-mopt.json \
  --config generated-config.json \
  --pretty

# Include HLD/LLD consistency check
python3 "$SKILL_ROOT/scripts/validate-design.py" \
  --ip-plan parsed-ipplan.json \
  --hld HLD.md \
  --lld LLD.md \
  --pretty
```

## Score interpretation

| Score | Meaning |
|---|---|
| 100 | Clean |
| 80-99 | Some warnings to review |
| 50-79 | Errors that need fixing |
| <50 | Critical design flaws |

## See also

- `scripts/validate-design.py` — the validator
- `scripts/parse-ip-plan.py` — produces the IP Plan JSON
- `scripts/parse-mopt.py` — produces the MOP-T JSON
- `scripts/generate-config.py` — produces the config JSON
