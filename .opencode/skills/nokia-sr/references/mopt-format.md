# MOP-T (Method of Procedure — Technical) expected structure

A MOP-T is the step-by-step implementation plan for a network change.
When the user provides a MOP-T document (Word, PDF, or markdown), the
skill should convert it to markdown first (via `scripts/pdf-to-markdown.sh`
or a similar tool) then extract structured requirements.

## Expected sections

A well-written MOP-T should contain most of these sections.  The
`scripts/parse-mopt.py` looks for them by heading keywords.

| Section keyword | Content | Mapped to |
|---|---|---|
| `destino` / `alcance` / `scope` | Qué se va a implementar | metadata |
| `topologia` / `topology` / `diagrama` | Diagrama de red (referencia) | metadata |
| `configuracion` / `configuration` / `config` | Config snippets (SROS / SRL) | services |
| `interfaces` / `puertos` / `ports` | Interfaces a configurar | interfaces |
| `bgp` / `routing` / `protocolos` | BGP peers, políticas | bgp_peers, policies |
| `vprn` / `vrf` / `l3vpn` / `service` | VPRN / network-instance | services |
| `vlan` / `vlan tagging` | VLAN tags | vlans |
| `ip` / `direccionamiento` / `addressing` | IP allocation | subnets |
| `verificacion` / `verification` / `validation` | Comandos post-cambio | verification |
| `rollback` / `backout` / `reversion` | Plan de reversión | rollback |
| `riesgo` / `risk` / `impacto` | Impacto del cambio | risk |
| `aprobacion` / `approval` / `cambio` | Fechas, aprobaciones | metadata |

## Extracted JSON (from parse-mopt.py)

```
{
  "metadata": {
    "title": "MOP-T: New BGP peering for Customer A",
    "device": "PE-1",
    "target_nos": "sros" | "srlinux" | "both",
    "risk_level": "low" | "medium" | "high",
  },
  "services": [
    {
      "type": "vprn" | "bgp" | "interface" | "vlan",
      "name": "Customer-A",
      "interface": "1/1/c1",
      "vlan": 100,
      "ip": "10.0.1.1/30",
      "peer_ip": "10.0.1.2",
      "bgp_as": 65010,
      "bgp_local_as": 65000,
    }
  ],
  "verification": [ "show router bgp summary", ... ],
  "rollback": [ "configure router bgp group customer-peers"
                "    no neighbor 10.0.1.2", ... ],
}
```

## How the skill should use it

1. Convert the MOP-T document to markdown if needed.
2. Run `scripts/parse-mopt.py <file.md>` to get structured JSON.
3. Merge with IP Plan JSON from `parse-ip-plan.py`.
4. Pass the merged variables to `scripts/generate-config.py`.

If the MOP-T is missing critical sections (verification, rollback), the
skill should warn the user and offer to generate them from the templates.

## See also

- `scripts/parse-mopt.py` — MOP-T parser
- `scripts/generate-config.py` — consumes parsed MOP-T + IP Plan
- `config-templates/` — templates fillable from extracted variables
