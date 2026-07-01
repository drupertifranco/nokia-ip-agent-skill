---
name: nokia-sr
description: "Use when you need to configure, troubleshoot, or operate a Nokia SR network device - SR OS (SROS, 7750/7250/7950) or SR Linux (SRL). Covers detection of the NOS, software version, YANG models, config formats (MD-CLI / classic CLI / sr_cli), NETCONF / MD-CLI / gNMI / JSON-RPC operations, BGP / L3 services / interfaces / LAG recipes, ready-to-fill configuration templates, troubleshooting playbooks, IP Plan parsing (Excel/CSV), MOP-T parsing, automated config generation from MOP-T + IP Plan, HLD/LLD design validation, YANG-indexed schema validation, NETCONF config push with HITL approval, and auto-generated MOP documentation."
---

# Nokia SR (SR OS & SR Linux) — configuration, operations, troubleshooting

A self-driven skill for working with Nokia's two network operating systems:

- **SR OS** (SROS) — classic 7750 SR / 7250 IXR / 7950 XRS, TiMOS-based.
- **SR Linux** (SRL) — newer Linux-based, fully YANG-modelled.

This skill is **autonomous by default**: it walks a fixed checklist before
answering, fetches YANG on its own, picks the right reference, and only
asks the user when the missing information is truly blocking.

## Auto-walk checklist — run this before every response

1. **Detect the NOS** (SROS vs SRL) from the user's text, the config
   snippet, or the device. If it is still ambiguous, ask **one** focused
   question — do not loop on clarification.
   See `references/global/detecting-nos.md`.
2. **Pin the software version** (`25.10.R4` for SROS, `25.10.3` for SRL).
   If the user did not give it and the device is reachable, ask for `show
   version` output. Do not guess.
3. **Ensure YANG models for that version are local** — run
   `scripts/ensure-yang.sh <nos> <version>` (or `latest`). Do not ask
   permission; this is the skill's standard first action. The script caches
   under `~/.cache/nokia-sr/yang/`; subsequent runs are instant.
4. **Pick the dispatch target** (next section) by matching the user's
   intent to a recipe, a config-template, the troubleshooting playbook,
   or a corpus manual.
5. **Read only what you need.** The corpus is 77 MB of `.md`; never
   slurp a whole manual. Use `scripts/find-topic.sh "<keyword>" -n 5` to
   locate the right chapter, then read the surrounding context.
6. **Verify before answering.** For config questions, validate the path /
   keyword against the YANG model for the pinned version. For
   troubleshooting, read the `references/troubleshooting.md` first-3-commands
   pattern and only deviate if the symptom is novel.
7. **If the user provides an IP Plan (Excel/CSV) or MOP-T (doc + scripts):
    run the pipeline.** First parse, then generate, then validate — see
    the "Pipeline: IP Plan + MOP-T → config" section below.
8. **If the user asks to push config to a device: validate first, then
    push with HITL.** Use `config-builder.py` to generate validated XML
    against the YANG index, then `config-pusher.py --dry-run` to preview
    the diff, wait for explicit approval, commit, capture post-state,
    and auto-generate the MOP via `mop-generator.py`.
9. **Hand back the diff + verification commands.** The user must be able
    to confirm the change took effect. Show the diff and the
    `show` / `info from state` commands to confirm.

## Dispatch table — by intent

| User intent (keywords) | Action | Files to read |
|---|---|---|
| "configure BGP" / "BGP neighbor" / "BGP peer" | Use template + recipe | `config-templates/bgp-customer-peering.md` + `recipes/bgp.md` + corpus `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md` |
| "BGP session is down" / "BGP stuck in Active" / "BGP neighbor not coming up" | Use playbook | `references/troubleshooting.md` (BGP section) + `recipes/bgp.md` |
| "create VPRN" / "L3VPN" / "customer VRF" / "ip-vrf" | Use template + recipe | `config-templates/vprn-customer.md` + `recipes/l3-services.md` + corpus `MANUALS/Layer_3_Services_Guide_IES_and_VPRN_26.3.R1.md` |
| "VPRN routes not coming" / "RT mismatch" | Use playbook | `references/troubleshooting.md` (L3 services) + `recipes/l3-services.md` |
| "configure LAG" / "link aggregation" / "bundle ports" | Use template + recipe | `config-templates/interface-lag.md` + `recipes/interfaces.md` + corpus `MANUALS/Interface_Configuration_Guide_26.3.R1.md` |
| "LAG not coming up" / "MC-LAG standby" | Use playbook | `references/troubleshooting.md` (LAG section) + `recipes/interfaces.md` |
| "what version is the box" / "TiMOS" / "srlinux release" | Detect version | `references/sros/version-detection.md` or `references/srlinux/version-detection.md` |
| "is this SROS or SRL" / "what NOS" | Detect NOS | `references/global/detecting-nos.md` |
| "show command for X" / "syntax of X" | Search corpus | `scripts/find-topic.sh "X"` → read top hit's chapter |
| "I have a config snippet, is it right" | Validate | Cross-check the paths against YANG for the pinned version; see `references/global/yang-tooling.md` |
| Any "how do I do X on SR OS / SR Linux" | Use the recipes + corpus | Pick the matching recipe; fall back to `find-topic.sh` |
| "give me a config for Y" | Use the templates | `config-templates/` matching the feature |
| "EVPN / VPLS / MPLS / QoS / OAM" | Point to corpus | `references/corpus-index.md` (those recipes are not in MVP scope yet) |
| "parse IP Plan" / "IP Plan" / "Excel" / "CSV" / "hoja de IP" | Run parser | `scripts/parse-ip-plan.py <file>` → see `references/ip-plan-schema.md` |
| "parse MOP-T" / "MOP-T" / "Method of Procedure" / "MOP" | Run parser | `scripts/parse-mopt.py <file.md>` → see `references/mopt-format.md` |
| "generate config from MOP-T" / "generate script" / "dame el script" / "generame la config" | Run pipeline | `scripts/parse-ip-plan.py` → `scripts/generate-config.py` (auto-detect template) → validate |
| "validate HLD" / "validate LLD" / "validate design" / "validar diseño" / "revisar diseño" | Run validator | `scripts/validate-design.py --ip-plan ... --hld ... --lld ...` → see `references/hld-lld-validation.md` |
| "validate config" / "sanity check" / "pre-check" / "post-check" | Run validator | `scripts/validate-design.py --ip-plan ... --config ...` |
| "push config" / "push to router" / "deploy config" / "apply change" / "commit config" | Run pusher | `scripts/config-builder.py` → `scripts/config-pusher.py` (NETCONF + HITL) |
| "generate MOP" / "Method of Procedure" / "document change" / "operations report" | Run MOP gen | `scripts/mop-generator.py <result.json>` |
| "validate value" / "check YANG" / "YANG range" / "what type is" / "valid value" | Query YANG index | `scripts/yang-reader.py <query>` → returns type, range, constraints |
| "build config" / "generate XML" / "NETCONF payload" / "create payload" | Run builder | `scripts/config-builder.py --intent <file>` → validated NETCONF XML |
| "list YANG modules" / "available models" / "YANG index" | List modules | `scripts/yang-indexer.py --list-modules` |

If the dispatch table doesn't have a row for the user's intent, default
to: read `references/corpus-index.md` for the right manual, then
`scripts/find-topic.sh` to locate the chapter, then propose a config from
the closest recipe / template.

## Pipeline: IP Plan + MOP-T → functional config script

When the user provides an IP Plan (Excel/CSV) or a MOP-T document
(Word/PDF), run these steps in order:

```mermaid
flowchart LR
    IP[IP Plan .xls/.csv] --> parse-ip-plan.py --> vars[JSON variables]
    MOP[MOP-T .md] --> parse-mopt.py --> reqs[JSON requirements]
    vars + reqs --> generate-config.py --> config[Config script]
    config --> validate.py --> report[Validation report]
```

1. **Parse the IP Plan** — `scripts/parse-ip-plan.py <file> --pretty`
   Produces structured JSON: subnets, loopbacks, interfaces, BGP peers,
   VLANs.  See `references/ip-plan-schema.md` for column format.

2. **Parse the MOP-T** — Convert to markdown first if needed
   (`scripts/pdf-to-markdown.sh`), then
   `scripts/parse-mopt.py <file.md> --pretty`.
   Extracts services, verification commands, rollback steps.
   See `references/mopt-format.md` for expected structure.

3. **Merge and generate config** —
   `scripts/generate-config.py <vars.json> --mopt <mopt.json> --template auto
   --rollback --pretty`
   Auto-detects which template to use (bgp, vprn, lag).  Outputs both SROS
   MD-CLI and SRL sr_cli.  See `scripts/generate-config.py --list-templates`.

4. **Validate the design** —
   `scripts/validate-design.py --ip-plan vars.json --mopt mopt.json
   --config config.json --pretty`
   Checks subnet overlap, duplicate IPs, BGP peer placement, ASN
   consistency, missing sections.  Optionally validate HLD→LLD consistency
   with `--hld HLD.md --lld LLD.md`.
   See `references/hld-lld-validation.md`.

5. **Add verification + rollback** from the MOP-T's and the generator's
   output.  Never deliver a config without the commands to confirm it and
   the steps to undo it.

If the user provides only an IP Plan (no MOP-T), guess the intent from the
data: if it has BGP peers → use bgp-customer-peering template; if it has
interfaces with non-Base VRFs → use vprn-customer template.

## Loaded references

### Global (both NOSes)
- `detecting-nos.md` — tell SROS and SRL apart (file, config, device, banner).
- `yang-models.md` — how the cached `ensure-yang.sh` flow works.
- `yang-tooling.md` — pyang / yanglint offline validation, no install needed.
- `language-server.md` — srpls / vscode-sr setup.
- `corpus-index.md` — topic → manual map for the 57 converted PDFs.
- `troubleshooting.md` — symptom → subsystem → first-3-commands playbook.
- `ip-plan-schema.md` — expected IP Plan column format (English/Spanish).
- `mopt-format.md` — expected MOP-T section structure.
- `hld-lld-validation.md` — design validation rules and score interpretation.

### Recipes (per feature, MVP)
- `recipes/bgp.md`
- `recipes/l3-services.md`
- `recipes/interfaces.md`

### Config templates (parameterized, ready to fill)
- `config-templates/bgp-customer-peering.md`
- `config-templates/vprn-customer.md`
- `config-templates/interface-lag.md`

### Pipeline scripts
- `scripts/parse-ip-plan.py` — Excel/CSV → structured JSON (auto-detect columns).
- `scripts/parse-mopt.py` — MOP-T markdown → service requirements JSON.
- `scripts/generate-config.py` — JSON vars + template → SROS + SRL config + rollback.
- `scripts/validate-design.py` — IP Plan + MOP-T + Config + HLD/LLD consistency checks.
- `scripts/fill-mopt.py` — Resolve `*{{var}}*` in MOP-T from IP Plan data.

### NETCONF & YANG pipeline (new)
- `scripts/yang-indexer.py` — Parse `.yang` files into queryable JSON index (by grouping, path).
- `scripts/yang-reader.py` — Query the YANG index by path/name → type, range, description.
- `scripts/config-builder.py` — Intent (JSON) → validated NETCONF XML payload.
- `scripts/config-pusher.py` — Push XML payload via NETCONF with HITL approval, diff, rollback.
- `scripts/mop-generator.py` — PushResult JSON → formatted MOP markdown.

### Per-NOS
- SROS: `sros/{version-detection,config-format,operate}.md`
- SRL: `srlinux/{version-detection,config-format,operate}.md`

## Operational autonomy — principles

- **Fetch YANG before answering.** Don't propose syntax from memory.
  Paths are case-sensitive and version-dependent.
- **Pick a recipe / template first; do not invent structure.** If a
  template covers the request, use it; if a recipe gives the checklist,
  walk it. Only diverge when the user's situation is genuinely novel.
- **Validate the diff against YANG for the pinned version** before
  showing it. Especially check leaf names, presence containers, and
  any list-key format (e.g. `interface "intf.sub"` in SROS, dot-notation
  `ethernet-1/1.0` in SRL).
- **One focused question beats five.** If you must ask, ask the one
  question that blocks the answer (e.g. "is the device in MD-CLI or
  classic CLI mode?"). Don't ask for facts you can detect.
- **Always include verification commands.** A config without `show` /
  `info from state` to confirm it is not complete.
- **Mirror structure, don't transcribe 77 MB.** The corpus is searchable;
  the model should `find-topic.sh` to a chapter, not load a whole manual.
- **For commit operations**, propose the compare/diff before the
  commit (SROS `compare` / `md-compare`, SRL `diff` / `commit validate`).
- **SR OS only**: confirm `configuration-mode` (`classic` / `mixed` /
  `model-driven`) before any NETCONF candidate edit; set `nc:operation`
  explicitly. See `references/sros/operate.md`.
- **Both NOSes have a flat config form** that round-trips as valid input
   (`info flat` for SROS, `info flat` for SRL too — same word, slightly
   different output shape).
- **When the user provides an IP Plan or MOP-T, run the full pipeline.**
   Don't ask "should I parse this?" — do it.  Parse → generate → validate
   in one pass.
- **Validate the design before handing back the config.**  The
   `validate-design.py` script catches subnet overlaps, duplicate IPs, BGP
   peers in wrong subnets, and HLD↔LLD consistency issues.  Show the
   validation score and any errors/warnings alongside the config.
- **Always generate rollback.**  If the user didn't provide a rollback plan
    in the MOP-T, use `generate-config.py --rollback` to produce one, but
    mark it as "review before applying" (the auto-rollback is heuristic).
- **For NETCONF operations: always dry-run first.** No config hits the
    candidate datastore without the user seeing the diff. Use
    `config-pusher.py --dry-run` to preview. Only commit when the user
    says "yes" (HITL). Never skip HITL unless `--no-hitl` is explicitly
    set for CI/automation.
- **Validate against YANG before pushing.** Use `config-builder.py` to
    check types, ranges, and mandatory fields against the indexed YANG
    schema. Never push a value without confirming it's within the
    allowed range (e.g., MTU 512..9800 for ethernet ports).
- **Auto-generate MOP after every push.** The `mop-generator.py` creates
    an audit-ready document with pre/post state, diff, timeline, and
    rollback instructions. Store it alongside the change.

## Quick command reference

```bash
# Fetch YANG for the pinned version (cached after first run)
"$SKILL_ROOT/scripts/ensure-yang.sh" sros 25.10.R4
"$SKILL_ROOT/scripts/ensure-yang.sh" srlinux 25.10.3
"$SKILL_ROOT/scripts/ensure-yang.sh" sros latest

# Search the converted PDF corpus for a topic
"$SKILL_ROOT/scripts/find-topic.sh" "BGP neighbor" -n 5
"$SKILL_ROOT/scripts/find-topic.sh" "EVPN" "ELAN" -n 3
NOKIA_SR_CORPUS_DIR=/path/to/MANUAL_MD "$SKILL_ROOT/scripts/find-topic.sh" "VPRN"

# Pipeline: IP Plan + MOP-T → config
python3 "$SKILL_ROOT/scripts/parse-ip-plan.py" ip-plan.xlsx --pretty -o vars.json
python3 "$SKILL_ROOT/scripts/parse-mopt.py" mopt.md --pretty -o reqs.json
python3 "$SKILL_ROOT/scripts/generate-config.py" vars.json \
  --mopt reqs.json --template auto --rollback --pretty

# Pipeline: validate design
python3 "$SKILL_ROOT/scripts/validate-design.py" \
  --ip-plan vars.json --mopt reqs.json --config config.json \
  --hld HLD.md --lld LLD.md --pretty

# List available config templates
python3 "$SKILL_ROOT/scripts/generate-config.py" --list-templates

# NETCONF & YANG pipeline
python3 "$SKILL_ROOT/scripts/yang-indexer.py" ~/.cache/nokia-sr/yang/sros/<version> \
  --modules nokia-conf-port,nokia-conf-router -o yang-models/core.json
python3 "$SKILL_ROOT/scripts/yang-reader.py" "mtu" -i yang-models/core.json
python3 "$SKILL_ROOT/scripts/yang-reader.py" "mtu" --format text  # human-readable
python3 "$SKILL_ROOT/scripts/config-builder.py" --intent intent.json
python3 "$SKILL_ROOT/scripts/config-builder.py" \
  --path /configure/port/1_1_c1_1/ethernet/mtu --set mtu=9214 --validate
python3 "$SKILL_ROOT/scripts/config-pusher.py" payload.xml \
  --device device.json --dry-run
python3 "$SKILL_ROOT/scripts/config-pusher.py" payload.xml \
  --devices devices.json --no-hitl --output results/
python3 "$SKILL_ROOT/scripts/mop-generator.py" result.json \
  --title "MTU change" --author "John Doe" -o MOP-001.md
```

`SKILL_ROOT` is the directory that contains this `SKILL.md` — resolve it
relative to the host (Claude Code: `${CLAUDE_PLUGIN_ROOT}`; OpenCode
local install: the directory above `scripts/`).
