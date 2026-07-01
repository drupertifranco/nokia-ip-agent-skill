# Corpus index — Nokia SR manuals (release 26.3.R1)

This is the **canonical map** from topic to manual. The skill reads this before
opening any manual. Paths are relative to `nokia-docs/MANUAL_MD/` (the
converted-PDF corpus produced by `pdf-to-markdown.sh`).

Each row lists the **primary** manual (read this first) and **complement(s)**
(read when you need deep-dive / CLI variants). For the very large references
(`MD-CLI_Command_Reference_Guide` and `Classic_CLI_Command_Reference_Guide`)
use `find-topic.sh` to grep inside them rather than loading the whole file.

## Routing protocols

| Topic | Primary | Complement(s) |
|---|---|---|
| BGP (eBGP / iBGP / RR / MP-BGP) | `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md` | `Advanced Configuration Guides/Unicast_Routing_Protocols_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| OSPF / OSPFv3 | `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md` | `Advanced Configuration Guides/Unicast_Routing_Protocols_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| IS-IS | `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md` | `Advanced Configuration Guides/Unicast_Routing_Protocols_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| RIP / policy routing | `MANUALS/Unicast_Routing_Protocols_Guide_26.3.R1.md` | — |
| Multicast (IGMP, PIM, MSDP, mLDP) | `MANUALS/Multicast_Routing_Protocols_Guide_26.3.R1.md` | — |

## MPLS and Segment Routing

| Topic | Primary | Complement(s) |
|---|---|---|
| MPLS basics / LDP / RSVP-TE | `MANUALS/MPLS_Guide_26.3.R1.md` | `Advanced Configuration Guides/MPLS_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| Segment Routing (SR-MPLS / SR-ISIS / SR-OSPF) | `MANUALS/Segment_Routing_and_PCE_User_Guide_26.3.R1.md` | `Advanced Configuration Guides/Segment_Routing_and_PCE_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| PCE / PCC | `MANUALS/Segment_Routing_and_PCE_User_Guide_26.3.R1.md` | — |

## Services (L2 / L3 / subscriber)

| Topic | Primary | Complement(s) |
|---|---|---|
| Services overview (which service for which job) | `MANUALS/Services_Overview_Guide_26.3.R1.md` | `Advanced Configuration Guides/Services_Overview_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| VPLS / EVPN / EPIPE / L2 (Layer 2 Services) | `MANUALS/Layer_2_Services_and_EVPN_Guide_26.3.R1.md` | `Advanced Configuration Guides/L2_Services_and_EVPN_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| VPRN (Layer 3 VPN) / IES (IP-VPN-less) | `MANUALS/Layer_3_Services_Guide_IES_and_VPRN_26.3.R1.md` | `Advanced Configuration Guides/Layer_3_Services_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| BNG / subscriber / DHCP / RADIUS / PPPoE | `MANUALS/Triple_Play_Service_Delivery_Architecture_Guide_26.3.R1.md`, `MANUALS/BNG_CUPS_User_Plane_Function_Guide_26.3.R1.md` | `Advanced Configuration Guides/Triple_Play_Service_Delivery_Architecture_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| Service quick reference (CLI matrix) | `MANUALS/Services_Configuration_Quick_Reference_Guide_26.3.R1.md` | — |
| Peering quick reference (commands) | `MANUALS/Peering_Quick_Reference_Guide_26.3.R1.md` | — |

## Interfaces / forwarding plane

| Topic | Primary | Complement(s) |
|---|---|---|
| Port config / LAG / MC-LAG / QinQ | `MANUALS/Interface_Configuration_Guide_26.3.R1.md` | `Advanced Configuration Guides/Interface_Configuration_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| Router base (system, interfaces card/chassis) | `MANUALS/Router_Configuration_Guide_26.3.R1.md` | `Advanced Configuration Guides/Router_Configuration_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| QoS / SAP-egress / HQoS / queues | `MANUALS/Quality_of_Service_Guide_26.3.R1.md` | `Advanced Configuration Guides/Quality_of_Service_Adv_Config_Guide_for_Classic_CLI.md` |
| ISA / ESA / multiservice (legacy) | `MANUALS/Multiservice_ISA_and_ESA_Guide_26.3.R1.md` | `Advanced Configuration Guides/Multiservice_ISA_and_ESA_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |

## Operations, OAM, system

| Topic | Primary | Complement(s) |
|---|---|---|
| OAM / CFM / SAA / BFD / TWAMP | `MANUALS/OAM_and_Diagnostics_Guide_26.3.R1.md` | `Advanced Configuration Guides/OAM_and_Diagnostics_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| System management / boot / config files | `MANUALS/System_Management_Guide_26.3.R1.md` | `Advanced Configuration Guides/System_Management_Adv_Config_Guide_for_{MD,Classic}_CLI.md` |
| `info` / show / monitor / clear commands | `MANUALS/Clear_Monitor_Show_Tools_CLI_Command_Reference_Guide_26.3.R1.md` | — |
| Log events / alarms catalog | `MANUALS/Log_Events_Guide_26.3.R1.md` | — |
| MD-CLI command syntax (the bible, 15 MB) | `MANUALS/MD-CLI_Command_Reference_Guide_26.3.R1.md` | — |
| Classic CLI command syntax (the bible, 13 MB) | `MANUALS/Classic_CLI_Command_Reference_Guide_26.3.R1.md` | — |
| MD-CLI user guide / navigation | `MANUALS/MD-CLI_User_Guide_26.3.R1.md` | `MANUALS/MD-CLI_Quick_Reference_Guide_26.3.R1.md` |

## Emulation / labs

| Topic | Primary | Complement(s) |
|---|---|---|
| SR-SIM (SR OS simulator) | `MANUALS/SR-SIM_Installation_and_Setup_Guide_26.3.R1.md` | — |
| vSIM (virtual SR) | `MANUALS/vSIM_Installation_and_Setup_Guide_26.3.R1.md` | — |

## Reference

| Topic | Primary |
|---|---|
| Acronyms | `MANUALS/Acronyms_Reference_Guide_26.3.R1.md` |
| Documentation map (how the manuals relate) | `MANUALS/Guide_to_Documentation_26.3.R1.md` |
| RADIUS attributes | `MANUALS/RADIUS_Attributes_Reference_Guide_26.3.R1.md` |
| Diameter Gx AVPs | `MANUALS/Gx_AVPs_Reference_Guide_26.3.R1.md` |
| Diameter Gy AVPs | `MANUALS/Gy_AVPs_Reference_Guide_26.3.R1.md` |

## How to use this index

1. Match the user's question to a topic row.
2. Open the **primary** manual at the right chapter (use `find-topic.sh` to
   locate it — these .md files are 1–15 MB each and won't fit in context whole).
3. If the primary doesn't have what you need, fall back to the **complement**
   for the matching CLI flavor (MD-CLI vs Classic).
4. For exact command syntax (the leaf-level `info from state ...` /
   `show router ...`), grep inside `MD-CLI_Command_Reference_Guide` or
   `Clear_Monitor_Show_Tools_CLI_Command_Reference_Guide`.
