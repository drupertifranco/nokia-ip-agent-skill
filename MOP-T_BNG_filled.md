**Integration BNG/CGNAT/Peering | Verla**

Method of Procedure | Template Document

|  |  |
| --- | --- |
| Author | Cesar Colorado |
| Contributors | Nokia |
| Owner | Nokia |
| Organization | Verla Colombia |
| Approvers | Verla Colombia |
| Document ID | MOP Template |

Jun 2026, Version 1.2

# Table of Contents

[Table of Contents 2](#_Toc232617845)

[Document Updates 4](#_Toc232617846)

[List of Tables 5](#_Toc232617847)

[1 About This Document 6](#_Toc232617848)

[1.1 Purpose 6](#_Toc232617849)

[1.2 Scope and Exclusions 6](#_Toc232617850)

[1.3 Assumptions 6](#_Toc232617851)

[1.4 References 6](#_Toc232617852)

[1.5 Authorization and Approval 6](#_Toc232617853)

[1.6 Distribution 7](#_Toc232617854)

[2 Management Out of Band 8](#_Toc232617855)

[2.1 Configuration Mode 8](#_Toc232617856)

[2.2 Management Out of Band Configuration 8](#_Toc232617857)

[3 System Configuration 9](#_Toc232617858)

[3.1 Configuration in 7750 SR-1 9](#_Toc232617859)

[4 Basic Configuration 17](#_Toc232617860)

[4.1 Port Configuration in 7750 SR-1 17](#_Toc232617861)

[5 Routing Configuration 18](#_Toc232617862)

[5.1 Routing Base Configuration in 7750 SR-1 18](#_Toc232617863)

[6 Service Configuration 21](#_Toc232617864)

[6.1 Port Configuration in 7750 SR-1 21](#_Toc232617865)

[6.2 Policies in 7750 SR-1 21](#_Toc232617866)

[6.3 VPRN OAM in 7750 SR-1 25](#_Toc232617867)

[6.4 Radius in 7750 SR-1 26](#_Toc232617868)

[6.5 Subscriber Management in 7750 SR-1 27](#_Toc232617869)

[6.6 Wholesale VPRN in 7750 SR-1 30](#_Toc232617870)

[6.7 ESA Configuration in 7750 SR-1 33](#_Toc232617871)

[6.8 NAT Group Configuration 34](#_Toc232617872)

[6.9 VPRN Peering (Outside) Configuration 35](#_Toc232617873)

[6.10 NAT Policy Configuration 41](#_Toc232617874)

[6.11 VPRN Residential (Inside) Configuration for BNG users 41](#_Toc232617875)

[6.12 VPRN Enterprise Configuration for BNG users 44](#_Toc232617876)

[6.13 VPRN Pyme-Premium Configuration for BNG users 46](#_Toc232617877)

# DocumentUpdates

|  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| |  |  |  |  | | --- | --- | --- | --- | | **Edition** | **Date** | **Content** | **Autor** | | 1.0 | 06/05/2026 | Initial Version | César Colorado | | 1.1 | 16/06/2026 | VPRN OAM:vrf-import/export policiesmodified and GRT-Leaking discarded.  ISIS: export policy discarded. | NDE Lat | | 1.2 | 22/06/2025 | Scripts included | NI team | |

# List of Tables

[Table 1-1 Document References 6](#_Toc232617878)

[Table 1-2 Nokia Approval 7](#_Toc232617879)

[Table 1-3 Customer Approval 7](#_Toc232617880)

[Table 1-4 Document Distribution 7](#_Toc232617881)

# About This Document

## Purpose

This document provides a template transcript of the target architecture and logical design of the BNG/CGNAT/Peeringdeployment proposed by Nokia forVerla’s Network.

This document reflects the information available at the time of writing. This document will be a working document subject to regular change.

## Scope and Exclusions

The scope of this document is to provide the configurations to ensure a stable and scalable implementation of the BNG/CGNAT/Peering deployment in Verla’s Network.

## Assumptions

The following assumptions are made in this document:

* Specific configuration will be presented in an independent document.
* Configuration templates arepresented in this document.

## References

The following documents are referenced by this document:

|  |  |  |  |  |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Table 1-1 Document References   |  |  |  | | --- | --- | --- | | **N** | **Name** | **Published Date** | | 1 | HLD BNG-CGNAT VERLA\_v1.2.pptx | 12/06/2026 | |  |  |  | |

## Authorization and Approval

Name(s) of those who are approving the document for release.

|  |  |  |  |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Table 1-2 Nokia Approval   |  |  |  |  | | --- | --- | --- | --- | | **Name** | **Role** | **Date** | **Version** | | Adriana Melo | TPM |  |  | |

|  |  |  |  |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Table 1-3 Customer Approval   |  |  |  |  | | --- | --- | --- | --- | | **Name** | **Role** | **Date** | **Version** | |  |  |  |  | |

## Distribution

This document has/will be distributed to the following people:

|  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Table 1-4 Document Distribution   |  |  |  |  | | --- | --- | --- | --- | | **Name** | **Company** | **Role** | **Contact** | | Carlos Parra | Verla | Network Engineer | carlos.parra@verla.com.co | | Alexander Martinez | Verla | Network Engineer | operaciones@verla.com.co | | Derwin Ramirez | FYCO | Network Engineer | derwin.ramirez@fycotelecom.com | | César Colorado | NDE | Nokia | cesar.colorado\_monja@nokia.com | | Adriana Melo | TPM | Nokia | [adriana.melo@nokia.com](https://nokia-my.sharepoint.com/personal/cesar_colorado_monja_nokia_com/Documents/PROYECTOS-C-PF3Q1NGE/COSTA%20RICA/LIBERTY/adriana.melo%40nokia.com) | | Edward Velez | PM | Nokia | edward.velez@nokia.com | |

The primary intended audience is Verla’s engineering & operations teams and Nokia's engineering community assigned to the project for the deployment.

# Management Out of Band

## Configuration Mode

MD-CLI

======

configure global

system management-interface configuration-mode mixed

commit

CLI

===

configure system management-interface configuration-mode mixed

## Management Out of Band Configuration

bof private

configuration {

primary-location "cf3:\<<MANUAL:router-name>>.cfg"

}

image {

primary-location "cf3:\TiMOS-SR-26.3.R2\"

}

router "management" {

interface "management" {

cpm active {

ipv4 {

ip-address 172.31.1.1

prefix-length <<MANUAL:mask>>

}

}

}

static-routes {

route <<MANUAL:subnet>>{

next-hop <<MANUAL:mgmt-gw>>

}

}

}

system {

persistent-indices true

}

commit

*# COMMANDS TO VERIFY*

*admin show configuration bof*

# System Configuration

## Configuration in 7750 SR-1

configure global

card 1 {

admin-state enable

card-type iom-1

mda 1 {

mda-type me6-100gb-qsfp28

}

mda 2 {

mda-type me6-100gb-qsfp28

}

}

system{

name <<MANUAL:router-name>>

load-balancing {

l4-load-balancing true

lsr-load-balancing lbl-ip-l4-teid

mc-enh-load-balancing true

service-id-lag-hashing true

system-ip-load-balancing true

}

grpc {

admin-state enable

allow-unsecure-connection

gnmi {

admin-state enable

auto-config-save true

}

}

management-interface {

configuration-mode mixed

cli {

cli-engine [md-cli classic-cli]

}

configuration-save {

configuration-backups 50

incremental-saves false

}

netconf {

listen {

admin-state enable

}

}

yang-modules {

nokia-submodules true

nokia-combined-modules false

}

snmp {

admin-state enable

packet-size 9216

streaming {

admin-state enable

}

}

}

login-control {

login-banner true

pre-login-message {

message "................................................................\n: Welcome to Nokia SROS! :\n: :\n: This system is owned by VERLA COLOMBIA. If you are not :\n: authorized to access this system, exit immediately. :\n: Unauthorized access to this system is forbidden by company :\n: policies, national, and international laws. :\n: Unauthorized users are subject to criminal and civil :\n: penalties as well ascompany initiated disciplinary :\n: proceedings. :\n................................................................\n"

}

ssh {

inbound-max-sessions 5

}

}

security {

ftp-server true

dist-cpu-protection {

policy "\_default-access-policy" {

protocol all-unspecified {

enforcement {

static {

policer-name "access"

}

}

}

static-policer "access" {

exceed-action {

action discard

}

rate {

packets {

limit 6000

}

}

}

}

policy "\_default-network-policy" {

protocol all-unspecified {

enforcement {

static {

policer-name "network"

}

}

}

protocol bgp {

enforcement {

static {

policer-name "null"

}

}

}

protocol isis {

enforcement {

static {

policer-name "null"

}

}

}

protocol rsvp {

enforcement {

static {

policer-name "null"

}

}

}

static-policer "network" {

exceed-action {

action low-priority

}

rate {

packets {

limit 3000

}

}

}

static-policer "null" {

}

}

}

aaa {

local-profiles {

profile "administrative"{

default-action permit-all

entry 10 {

match "configure system security"

action permit

}

entry 20 {

match "show system security"

action permit

}

entry 30 {

match "tools perform security"

action permit

}

entry 40 {

match "tools dump security"

action permit

}

entry 42 {

match "tools dump system security"

action permit

}

entry 50 {

match "admin system security"

action permit

}

entry 100 {

match "configure li"

action deny

}

entry 110 {

match "show li"

action deny

}

entry 111 {

match "clear li"

action deny

}

entry 112 {

match "tools dump li"

action deny

}

netconf {

base-op-authorization {

action true

cancel-commit true

close-session true

commit true

copy-config true

create-subscription true

delete-config true

discard-changes true

edit-config true

get true

get-config true

get-data true

get-schema true

kill-session true

lock true

validate true

}

}

}

profile "default"{

entry 10 {

match "exec"

action permit

}

entry 20 {

match "exit"

action permit

}

entry 30 {

match "help"

action permit

}

entry 40 {

match "logout"

action permit

}

entry 50 {

match "password"

action permit

}

entry 60 {

match "show config"

action deny

}

entry 65 {

match "show li"

action deny

}

entry 66 {

match "clear li"

action deny

}

entry 67 {

match "tools dump li"

action deny

}

entry 68 {

match "state li"

action deny

}

entry 70 {

match "show"

action permit

}

entry 75 {

match "state"

action permit

}

entry 80 {

match "enable-admin"

action permit

}

entry 90 {

match "enable"

action permit

}

entry 100 {

match "configure li"

action deny

}

}

profile "read-only" {

entry 15 {

match "mtrace"

action permit

}

entry 20 {

match "exit"

action permit

}

entry 25 {

match "oam"

action permit

}

entry 30 {

match "help"

action permit

}

entry 35 {

match "back"

action permit

}

entry 40 {

match "logout"

action permit

}

entry 45 {

match "mrinfo"

action permit

}

entry 50 {

match "mstat"

action permit

}

entry 55 {

match "monitor"

action permit

}

entry 60 {

match "show config"

action permit

}

entry 65 {

match "show li"

action permit

}

entry 70 {

match "show"

action permit

}

entry 75 {

match "admin display-config"

action permit

}

entry 80 {

match "traceroute"

action permit

}

entry 85 {

match "tree"

action permit

}

entry 90 {

match "pwc"

action permit

}

entry 95 {

match "ping"

action permit

}

}

}

}

ssh {

preserve-key true

server-cipher-list-v2 {

cipher 190 {

name aes256-ctr

}

cipher 192 {

name aes192-ctr

}

cipher 194 {

name aes128-ctr

}

delete cipher 200

delete cipher 205

delete cipher 225

delete cipher 230

}

client-cipher-list-v2 {

cipher 190 {

name aes256-ctr

}

cipher 192 {

name aes192-ctr

}

cipher 194 {

name aes128-ctr

}

delete cipher 200

delete cipher 205

delete cipher 225

delete cipher 230

}

server-mac-list-v2 {

mac 200 {

name hmac-sha2-512

}

mac 210 {

name hmac-sha2-256

}

delete mac215

delete mac220

delete mac225

delete mac240

}

client-mac-list-v2 {

mac 200 {

name hmac-sha2-512

}

mac 210 {

name hmac-sha2-256

}

delete mac215

delete mac220

delete mac225

delete mac240

}

server-kex-list-v2 {

kex 1 {

name diffie-hellman-group16-sha512

}

kex 2 {

name diffie-hellman-group14-sha256

}

}

}

user-params {

local-user {

password {

complexity-rules {

minimum-length 8

required {

lowercase 1

uppercase 1

numeric 1

special-character 1

}

}

}

user "admin" {

password *Nok1@2026 #change by customer after the deployment*

restricted-to-home false

access {

console true

ftp true

snmp true

netconf true

grpc true

}

console {

member ["administrative"]

}

}

user "nokia\_read\_only" {

password *Nok1@2026 #change by customer after the deployment*

restricted-to-home false

access {

console true

}

console {

member ["read-only"]

}

}

}

}

}

time {

zone {

standard {

name est

}

}

ntp {

admin-state enable

ntp-server {

}

server <<MANUAL:ntp-server-1>>router-instance "<<MANUAL:service-name>>" {

prefer true

}

server <<MANUAL:ntp-server-2>>router-instance "<<MANUAL:service-name>>" {

}

}

}

}

commit

# Basic Configuration

## Port Configuration in 7750 SR-1

#PORT/LAG FOR NETWORK INTERFACES(BNG ⬄ AGGREGATOR)

configure global

port1 {*# FORMAT X/Y/cZ*

admin-state enable

description BNG-CGNAT Integration

connector {

breakout *<<MANUAL:breakout>># c1-25g, c1-100g*

}

}

port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

admin-state enable

description BNG-CGNAT Integration

ethernet {

mode hybrid

encap-type dot1q

lldp {

dest-mac nearest-bridge {

receive true

transmit true

tx-tlvs {

port-desc true

sys-name true

sys-desc true

sys-cap true

}

}

}

}

}

lag <<MANUAL:lag-id>>{

admin-state enable

description BNG-CGNAT Integration

encap-type dot1q

mode hybrid

lacp {

mode active

administrative-key *<<MANUAL:id>> #same id as lag-id*

}

port <<MANUAL:port-id>>{*# FORMATX/Y/Cz/D*

}

}

commit

*# COMMANDS TO VERIFY*

show port 1

show port <<MANUAL:port-id>>

show port <<MANUAL:lag-id>>

# NOTE: CONFIGURATION FOR PORT TOWARDS ESA WILL BE PRESENTED IN CGNAT SECTION

# Routing Configuration

## Routing Base Configuration in 7750 SR-1

configure global

router "Base" {

autonomous-system 65000

router-id *<<MANUAL:router-id>> #same as ip system*

interface "system" {

ipv4 {

primary {

address 172.31.0.1

prefix-length 32

}

}

}

interface "loopback-grt" {

loopback

ipv4 {

primary {

address 172.31.0.1

prefix-length 32

}

}

}

interface loopback{

port *<<MANUAL:lag-id>>:1001*

ipv4 {

bfd {

admin-state enable

transmit-interval 100

receive 100

multiplier 3

}

primary {

address 172.31.0.1

prefix-length 31

}

}

}

bgp {

            admin-state enable

loop-detect discard-route

min-route-advertisement 2

vpn-apply-export true

vpn-apply-import true

rapid-withdrawal true

peer-ip-tracking true

rapid-update {

vpn-ipv4 true

}

group "iBGP" {

authentication-key <<MANUAL:password>>

peer-as *65001*

local-address 172.31.0.1

bfd-liveness true

family {

vpn-ipv4 true

route-target true

}

cluster {

cluster-id 172.31.0.1

}

local-as {

as-number *65001*

}

}

neighbor 172.31.0.1 { *#IP SYSTEM ACCESS AND AGGREATE ROUTERS*

admin-state enable

description *<<MANUAL:router-name>> # ACCESS AND AGGREATE ROUTERS*

group "iBGP"

}

}

        isis 0 {

            admin-state enable

            level-capability 2

            traffic-engineering true

            area-address [*49.0001*]

            timers {

                spf-wait {

                    spf-max-wait 2000

                    spf-initial-wait 200

                    spf-second-wait 100

                }

                lsp-wait {

                    lsp-initial-wait 100

                }

            }

            interface "loopback-grt" {

passive true

            }

            interface "system" {

            }

            interface loopback{ *#to Aggregator*

                hello-authentication-key <<MANUAL:password>>

                hello-authentication-type message-digest

                interface-type point-to-point

                bfd-liveness {

                    ipv4 {

                    }

                }

            }

            level 2 {

                wide-metrics-only true

            }

        }

        ldp {

            admin-state enable

}

mpls {

admin-state enable

interface loopback {

}

path "loose" {

admin-state enable

}

lsp *{{to\_router-name}}* {*#accessor aggregation router system-name*

admin-state enable

type p2p-rsvp

to *172.31.0.1#accessor aggregation router system-IP*

path-computation-method local-cspf

primary "loose" {

}

}

}

rsvp {

admin-state enable

interface loopback{

bfd-liveness true

}

}

}

commit

*# COMMANDS TO VERIFY*

show router interface

ping 172.31.0.1

show router isis adjacency

show router mpls lsp

show router route-table

# Service Configuration

## Port Configuration in 7750 SR-1

# PORT/LAG FOR PEERING (CAN BE WITH OR WITHOUT LAG)

configure global

port1 {*# FORMAT X/Y/cZ*

admin-state enable

description BNG-CGNAT Integration

connector {

breakout *<<MANUAL:breakout>># c4-10g, c1-100g*

}

}

port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

admin-state enable

description BNG-CGNAT Integration

ethernet {

mode access

encap-type dot1q

}

}

lag <<MANUAL:lag-id>>{

admin-state enable

description BNG-CGNAT Integration

encap-type dot1q

mode access

lacp {

mode active

administrative-key *<<MANUAL:id>> #same id as lag-id*

}

port <<MANUAL:port-id>>{*# FORMATX/Y/Cz/D*

}

}

commit

*# COMMANDS TO VERIFY*

show port 1

show port <<MANUAL:port-id>>

show port <<MANUAL:lag-id>>

# NOTE: CONFIGURATION FOR PORT TOWARDS ESA WILL BE PRESENTED IN CGNAT SECTION

## Policies in 7750 SR-1

configure global

policy-options {

community "vprn-*oam-servers*" {

member *"target:65000:<<MANUAL:vprn-id-oam>>*" { }

}

community "vprn-*oam-clients*" {

member *"target:65000:{{vprn-id-oam+1}}*" { }

}

community "vprn-*peering*" {

member *"target:65000:<<MANUAL:vprn-id-peering>>*" { }

}

community "vprn-*retail-residential*" {

member *"target:65000:<<MANUAL:vprn-id-residential>>*" { }

}

community "vprn-*retail-enterprise*" {

member *"target:65000:<<MANUAL:vprn-id-enterprise>>*" { }

}

community "vprn-*retail-pyme-premium*" {

member *"target:65000:<<MANUAL:vprn-id-pyme-premium>>*" { }

}

community "vprn-*wholesale*" {

member *"target:65000:<<MANUAL:vprn-id-wholesale>>*" { }

}

policy-statement "*import-vprn*-*residential*" {

entry 1000 {

from {

community {

name "*vprn-peering*"

}

}

action {

action-type accept

}

}

entry 2000 {

from {

community {

name "*vprn-oam-servers*"

}

}

action {

action-type accept

}

}

default-action {

action-type reject

}

}

policy-statement "*export-vprn-residential*" {

entry 1000 {

from {

protocol {

name [direct]

}

}

action {

action-type accept

community {

add ["*vprn-retail-residential*" "*vprn-oam-clients*"]

}

}

}

entry 2000 {

from {

protocol {

name [managed]

}

}

action {

action-type accept

community {

add ["*vprn-retail-residential*"]

}

}

}

default-action {

action-type reject

}

}

policy-statement "*import-vprn-pyme-premium*" {

entry 1000 {

from {

community {

name "*vprn-peering*"

}

}

action {

action-type accept

}

}

entry 2000 {

from {

community {

name "*vprn-oam-servers*"

}

}

action {

action-type accept

}

}

default-action {

action-type reject

}

}

policy-statement "*export-vprn-pyme-premium*" {

entry 1000 {

from {

protocol {

name [direct]

}

}

action {

action-type accept

community {

add ["*vprn-retail-pyme-premium*""*vprn-oam-clients*"]

}

}

}

default-action {

action-type reject

}

}

policy-statement "*import-vprn-enterprise*" {

entry 1000 {

from {

community {

name "*vprn-peering*"

}

}

action {

action-type accept

}

}

entry 2000 {

from {

community {

name "*vprn-oam-servers*"

}

}

action {

action-type accept

}

}

default-action {

action-type reject

}

}

policy-statement "*export-vprn-enterprise*" {

entry 1000 {

from {

protocol {

name [direct]

}

}

action {

action-type accept

community {

add ["*vprn-retail-enterprise*" "*vprn-oam-clients*"]

}

}

}

entry 2000 {

from {

protocol {

name [managed]

}

}

action {

action-type accept

community {

add ["*vprn-retail-enterprise*"]

}

}

}

default-action {

action-type reject

}

}

policy-statement "*import-vprn-oam*" {

entry 1000 {

from {

community {

name "*vprn-oam-servers*"

}

}

action {

action-type accept

}

}

default-action {

action-type reject

}

}

policy-statement *export-vprn-oam*{

entry 1000 {

from {

protocol {

name [direct]

}

}

action {

action-type accept

community {

add ["*vprn-oam-clients*"]

}

}

}

default-action {

action-type reject

}

}

}

commit

## VPRN OAM in 7750 SR-1

configure global

service {

vprn <<MANUAL:vprn-name-oam>> {

admin-state enable

service-id <<MANUAL:service-id>>

customer "1"

bgp-ipvpn {

mpls {

admin-state enable

route-distinguisher "172.31.0.1:<<MANUAL:service-id>>"

vrf-import {

policy ["*import-vprn-oam*"]

}

vrf-export {

policy ["*export-vprn-oam*"]

}

auto-bind-tunnel {

resolution filter

resolution-filter {

rsvp true

}

}

}

}

interface <<MANUAL:loopback-oam>>{*# this IP will be used by radius server*

loopback true

ipv4 {

primary {

address 172.31.0.1

prefix-length 32

}

}

}

radius {

server <<MANUAL:radius-server-name>> {

address 172.31.0.1

secret <<MANUAL:secret>>

accept-coa true

}

}

}

}

commit

## Radius in 7750 SR-1

configure global

aaa {

radius {

server-policy *"<<MANUAL:radius-server-policy-name>>"*{

servers {

router-instance *"vprn-name-oam"*

source-address *<<MANUAL:local-address>> #local interface in vprn oam*

server 1 {

server-name *"service-name"*

}

}

}

}

}

subscriber-mgmt {

radius-accounting-policy "<<MANUAL:radius-accounting-policy-name>>" {

radius-server-policy "<<MANUAL:radius-server-policy-name>>"

session-id-format number

update-interval {

interval 720

jitter 0

}

include-radius-attribute {

acct-authentic true

acct-delay-time true

acct-triggered-reason true

error-code true

circuit-id true

delegated-ipv6-prefix true

framed-ip-address true

framed-ip-netmask true

framed-ipv6-route true

framed-route true

ipv6-address true

mac-address true

nas-identifier true

remote-id true

sla-profile true

std-acct-attributes true

sub-profile true

subscriber-id true

user-name true

v6-aggregate-stats true

nas-port-id {

}

nas-port-type {

}

}

}

radius-authentication-policy "<<MANUAL:radius-authentication-policy-name>>" {

password *<<MANUAL:password-ont>> # considered in radius server*

radius-server-policy ""<<MANUAL:radius-server-policy-name>>"

re-authentication true

include-radius-attribute {

circuit-id true

dhcp-options true

dhcp-vendor-class-id true

dhcp6-options true

mac-address true

nas-identifier true

remote-id true

acct-session-id {

}

nas-port-id {

}

nas-port-type {

}

}

}

}

commit

## Subscriber Management in 7750 SR-1

configure global

qos {

sap-ingress *"<<MANUAL:sap-ingress-id>>"*{

description *"BNG-CGNAT Integration"*

policer 1 {

mbs <<MANUAL:mbs>>

rate {

pir <<MANUAL:pir>>

}

}

fc "af" {

policer 1

}

fc "be" {

policer 1

}

fc "ef" {

policer 1

}

fc "h1" {

policer 1

}

fc "h2" {

policer 1

}

fc "l1" {

policer 1

}

fc "l2" {

policer 1

}

fc "nc" {

policer 1

}

}

sap-egress *"<<MANUAL:sap-egress-id>>"* {

description *"BNG-CGNAT Integration"*

queue 1 {

rate {

pir <<MANUAL:pir>>

}

}

fc be {

queue 1

}

fc l2 {

queue 1

}

fc af {

queue 1

}

fc l1 {

queue 1

}

fc h2 {

queue 1

}

fc ef {

queue 1

}

fc h1 {

queue 1

}

fc nc {

queue 1

}

}

}

subscriber-mgmt {

ipoe-session-policy "ipoesessionpolicy" {

description "ipoesessionpolicy"

}

sub-profile "<<MANUAL:sub-profile-name>>" {

description "<<MANUAL:sub-profile-name>>"

collect-stats true

radius-accounting {

policy ["<<MANUAL:radius-accounting-policy-name>>"]

}

}

shcv-policy "true" {

periodic {

admin-state disable

}

trigger {

ip-conflict {

admin-state disable

}

host-limit-exceeded {

admin-state disable

}

inactivity {

admin-state enable

retry-count 2

timeout *10*

}

mobility {

admin-state disable

}

mac-learning {

admin-state disable

}

}

}

category-map "300" {

activity-threshold 1

category "1" {

ingress {

policer [1]

}

egress {

queue [1]

}

}

}

sla-profile "<<MANUAL:sla-profile-name>>" {

idle-timeout {

category-map-name "300"

category "1" {

timeout 600

action shcv

}

}

egress {

qos {

sap-egress {

policy-name "<<MANUAL:sap-egress-id>>"

overrides {

queue 1 {

stat-mode v4-v6

}

}

}

}

}

host-limits {

overall 2

ipv4 {

dhcp 1

}

ipv6 {

pd-ipoe-dhcp 1

wan-ipoe-dhcp 1

}

}

ingress {

qos {

sap-ingress {

policy-name "<<MANUAL:sap-ingress-id>>"

overrides {

policer 1 {

stat-mode v4-v6

}

}

}

}

}

}

sub-ident-policy *"sub-ident-policy-default"* {

sla-profile-map {

use-direct-map-as-default true

}

sub-profile-map {

use-direct-map-as-default true

}

}

auto-sub-id {

ipoe-key [mac]

}

msap-policy *"msap-policy-default"*{

sub-sla-mgmt {

subscriber-limit no-limit

sub-ident-policy *"sub-ident-policy-default"*

defaults {

sla-profile *"<<MANUAL:sla-profile>>" #sla profile with lowest value*

sub-profile *"sub-profile-default"*

subscriber-id {

sap-id

}

}

single-sub-parameters {

profiled-traffic-only true

}

}

ies-vprn-only-sap-parameters {

anti-spoof next-hop-ip-and-mac-addr

}

}

}

commit

## Wholesale VPRN in 7750 SR-1

configure global

pw-port <<MANUAL:id>>{*#n pw-port per access: Ejm 1000+n*

description *"{{Site-Name\_OLTX\_VLANX}}"*

sdp <<MANUAL:sdp-id>> {*# sdp-id per access: Ejm 1000*

admin-state enable

vc-id*<<MANUAL:vc-id>># n pw-port per access: Ejm 1000+n*

}

}

service {

sdp <<MANUAL:sdp-id>>{

admin-state enable

delivery-type mpls

path-mtu *9000 #mtu must match with mtu in access*

far-end {

ip-address 172.31.0.2

}

pw-port {

binding-port *lag-<<MANUAL:id>> # lag used towards agregate router*

}

lsp <<MANUAL:to-router-name>>{ }

}

vpls *"ESM-Capture-SAP"*{

admin-state enable

service-id <<MANUAL:service-id>>

customer "1"

service-mtu *9000 #mtu must match with mtu in access*

capture-sap pw-<<MANUAL:id>>:\* {

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

trigger-packet {

dhcp true

dhcp6 true

}

msap-defaults {

policy *"msap-policy-default"*

service-name <<MANUAL:vprn-name-wholesale>>

group-interface <<MANUAL:group-interface-residential>>

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

}

}

capture-sap pw-<<MANUAL:id>>:\* {

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

trigger-packet {

dhcp true

}

msap-defaults {

policy *"msap-policy-default"*

service-name <<MANUAL:vprn-name-wholesale>>

group-interface <<MANUAL:group-interface-enterprise>>

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

}

}

capture-sap pw-<<MANUAL:id>>:\* {

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

trigger-packet {

dhcp true

}

msap-defaults {

policy *"msap-policy-default"*

service-name <<MANUAL:vprn-name-wholesale>>

group-interface <<MANUAL:group-interface-pyme-premium>>

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

}

}

*# Add all capture sap*

}

vprn *"<<MANUAL:vprn-name-wholesale>>"* {

admin-state enable

service-id <<MANUAL:service-id>>

customer "1"

interface *"loopback-wholesale"*{

loopback true

ipv4 {

primary {

address <<MANUAL:ipv4-loopback-address>>

prefix-length 32

}

}

ipv6 {

address <<MANUAL:ipv6-loopback-address>> {

prefix-length 128

}

}

}

subscriber-interface *"subscriber-interface-wholesale"* {

wan-mode mode128

ipv4 {

unnumbered {

ip-int-name *"loopback-wholesale"*

}

}

ipv6 {

allow-unmatching-prefixes true

}

group-interface <<MANUAL:group-interface-residential-olt-X>>{

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

oper-up-while-empty true

shcv-policy "true"

ipv4 {

neighbor-discovery {

populate true

}

dhcp {

admin-state enable

server [<<MANUAL:ipv4-dhcp-server>>]

option-82 {

action replace

vendor-specific-option {

pool-name true

}

}

lease-populate {

max-leases *131071*

}

}

}

ipv6 {

dhcp6 {

relay {

admin-state enable

}

proxy-server {

admin-state enable

}

}

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

sap-session-limit *131071 # max sap-session allowed*

}

}

group-interface <<MANUAL:group-interface-enterprise-olt-X>>{

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

oper-up-while-empty true

shcv-policy-ipv4 "true"

ipv4 {

neighbor-discovery {

populate true

}

dhcp {

admin-state enable

server [<<MANUAL:ipv4-dhcp-server>>]

option-82 {

action replace

vendor-specific-option {

pool-name true

}

}

lease-populate {

max-leases *131071*

}

}

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

sap-session-limit *131071 # max sap-session allowed*

}

}

group-interface <<MANUAL:group-interface-pyme-premium-olt-X>>{

radius-auth-policy "<<MANUAL:radius-authentication-policy-name>>"

oper-up-while-empty true

shcv-policy-ipv4 "true"

ipv4 {

neighbor-discovery {

populate true

}

dhcp {

admin-state enable

server [<<MANUAL:ipv4-dhcp-server>>]

option-82 {

action replace

vendor-specific-option {

pool-name true

}

}

lease-populate {

max-leases *131071*

}

}

}

ipoe-session {

admin-state enable

ipoe-session-policy *"ipoe-session-default"*

sap-session-limit *131071 # max sap-session allowed*

}

}

}

}

}

## ESA Configuration in 7750 SR-1

#PORT FOR BNG CGNAT <-> ESA 400G

configure global

port1 {*# FORMAT X/Y/cZ*

        admin-state enable

description BNG-CGNAT Integration

        connector {

            breakout c1-100g

        }

    }

port1 {*# FORMAT X/Y/cZ*

        admin-state enable

description BNG-CGNAT Integration

        connector {

            breakout c1-100g

        }

    }

port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

admin-state enable

description *to\_ESA\_Server\_01\_VM2\_NIC0/Port1*

ethernet {

mode hybrid

dot1x {

tunneling true

}

}

}

port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

admin-state enable

description *to\_ESA\_Server\_01\_VM3\_NIC1/Port0*

ethernet {

mode hybrid

dot1x {

tunneling true

}

}

}

    esa 1 {

        admin-state enable

        description "ESA-01"

        host-port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

        }

        host-port <<MANUAL:port-id>>{ *# FORMATX/Y/Cz/1*

        }

        vm 1 {

            admin-state enable

            host-port <<MANUAL:port-id>>

            vm-type bb

            cores 15

            memory 115

        }

        vm 3 {

            admin-state enable

            host-port <<MANUAL:port-id>>

            vm-type bb

            cores 15

            memory 115

        }

    }

commit

*# COMMANDS TO VERIFY*

show port 1

show port <<MANUAL:port-id>>

show esa 1

show esa 1 detail

tools dump esa 1 port-connectivity

## NAT Group Configuration

configure global

    isa {

        nat-group 1 {

            admin-state enable

            description *"NAT-GROUP-1"*

            scaling-profile profile3

            redundancy {

                active-mda-limit 2

            }

            session-limits {

                watermarks {

                    low 70

                    high 90

                }

            }

            esa 1 vm 1 { }

            esa 1 vm 3 { }

        }

    }

commit

*# COMMANDS TO VERIFY*

show isa nat-group 1

show isa nat-system-resources esa-vm 1/1 detail

show isa nat-system-resources esa-vm 1/3 detail

## VPRN Peering (Outside) Configuration

configure global

policy-options {

prefix-list *"default-route-ipv4"* {

prefix 0.0.0.0/0 type exact {

}

}

prefix-list *"default-route-ipv6"* {

prefix ::/0 type exact {

}

}

prefix-list *"rejected-networks-ipv4"*{

prefix 10.0.0.0/8 type longer {*#DIRECCIONES PRIVADAS*

}

prefix 172.16.0.0/12 type longer {*#DIRECCIONES PRIVADAS*

}

prefix 192.168.0.0/16 type longer {*#DIRECCIONES PRIVADAS*

}

prefix 169.254.0.0/16 type longer { *#DIRECCIONES LINK LOCAL*

}

prefix 127.0.0.0/8 type longer { *#DIRECCIONES LOOPBACK*

}

prefix 192.0.2.0/24 type longer { *#DIRECCIONES TEST-NET-1*

}

prefix 198.51.100.0/24 type longer { *#DIRECCIONES TEST-NET-2*

}

prefix 203.0.113.0/24 type longer { *#DIRECCIONES TEST-NET-3*

}

prefix 224.0.0.0/4 type longer { *#DIRECCIONES MULTICAST*

}

prefix 240.0.0.0/4 type longer { *#DIRECCIONES EXPERIMENTAL*

}

prefix 192.0.0.0/24 type longer { *#DIRECCIONES Special-Purpose*

}

prefix 100.64.0.0/10 type longer { *#DIRECCIONES CGNAT*

}

prefix198.18.0.0/15 type longer {*#DIRECCIONES PRUEBAS LABORATORIO*

}

prefix0.0.0.0/8 type longer {*#DIRECCIONES RESERVADAS*

}

}

prefix-list *"**shorter-than-/24-ipv4"*{

prefix 0.0.0.0/0 type range {

start-length 25

end-length 32

}

}

prefix-list *"rejected-networks-ipv6"*{

prefix ::/96 type exact {

}

prefix ::/128 type exact {

}

prefix ::1/128 type exact {

}

prefix ::ffff:0.0.0.0/96 type exact {

}

prefix 2001:10::/28 type exact {

}

prefix 2001:db8::/32 type longer {

}

prefix 3ffe::/16 type exact {

}

prefix 5f00::/8 type exact {

}

prefix fc00::/7 type longer {

}

prefix fe80::/10 type longer {

}

prefix fec0::/10 type exact {

}

prefix ff00::/8 type exact {

}

}

prefix-list *"**shorter-than-/48-ipv6"*{

prefix ::/0 type range {

start-length 49

end-length 128

}

}

prefix-list *"verla-public-routes-ipv4"* {

prefix <<MANUAL:subnet>>type exact {*# public IPv4 in Verla*

}

}

prefix-list *"verla-global-routes-ipv6"* {

prefix <<MANUAL:subnet>>type exact {*# globalIPv6 in Verla*

}

}

policy-statement *import-from-<<MANUAL:provider>>-ipv4*{

entry 1000 {

from {

prefix-list [*"rejected-networks-ipv4"*]

}

action {

action-type reject

}

}

entry 2000 {

from {

prefix-list [*"shorter-than-/24-ipv4"*]

}

action {

action-type reject

}

}

entry 3000 {

from {

protocol {

name [bgp]

}

}

action {

action-type accept

local-preference <<MANUAL:local-preference>>

}

}

default-action {

action-type reject

}

}

policy-statement *export-to-<<MANUAL:provider>>-ipv4*{

entry 1 {

from {

prefix-list [*"default-route-ipv4"*]

}

action {

action-type reject

}

}

entry 1000 {

from {

prefix-list [*"rejected-networks-ipv4"*]

}

action {

action-type reject

}

}

entry 2000 {

from {

prefix-list [*"shorter-than-/24-ipv4"*]

}

action {

action-type reject

}

}

entry 3000 {

from {

prefix-list [*"verla-public-routes-ipv4"*]

}

action {

action-type accept

as-path-prepend{

as-path <<MANUAL:asn-public>>

repeat<<MANUAL:repeat>>

}

}

}

default-action {

action-type reject

}

}

policy-statement *import-from-<<MANUAL:provider>>-ipv6*{

entry 1000 {

from {

prefix-list [*"rejected-networks-ipv6"*]

}

action {

action-type reject

}

}

entry 2000 {

from {

prefix-list [*"shorter-than-/48-ipv6"*]

}

action {

action-type reject

}

}

entry 3000 {

from {

protocol {

name [bgp]

}

}

action {

action-type accept

local-preference <<MANUAL:local-preference>>

}

}

default-action {

action-type reject

}

}

policy-statement *export-to-<<MANUAL:provider>>-ipv6*{

entry 1 {

from {

prefix-list [*"default-route-ipv6"*]

}

action {

action-type reject

}

}

entry 1000 {

from {

prefix-list [*"rejected-networks-ipv6"*]

}

action {

action-type reject

}

}

entry 2000 {

from {

prefix-list [*"shorter-than-/48-ipv6"*]

}

action {

action-type reject

}

}

entry 3000 {

from {

prefix-list [*"verla-global-routes-ipv6"*]

}

action {

action-type accept

as-path-prepend{

as-path <<MANUAL:asn-public>>

repeat<<MANUAL:repeat>>

}

}

}

default-action {

action-type reject

}

}

}

service {

vprn *"peering"*{

admin-state enable

description *"vprn peering and nat outside"*

service-id <<MANUAL:vprn-id>>

customer *1*

autonomous-system <<MANUAL:verla-public-asn>>

interface *"loopback"* {*# interface to <<MANUAL:provider>>*

ingress-stats true

ipv4 {

urpf-check {

mode loose

}

bfd {

admin-state enable

transmit-interval 100

receive 100

multiplier 3

}

primary {

address 172.31.0.1

prefix-length <<MANUAL:mask>>

}

}

sap lag-*<<MANUAL:id>>:1001*{

}

}

bgp-ipvpn {

mpls {

admin-state enable

route-distinguisher "172.31.0.1:<<MANUAL:vpnr-id>>"

vrf-import {

policy ["*import-vprn-peering*"]

}

vrf-export {

policy ["*export-vprn-peering*"]

}

}

}

bgp {

ebgp-default-reject-policy {

import true

export true

}

group "BGP-IPv4" {

bfd-liveness true

split-horizon true

family {

ipv4 true

}

local-as {

as-number <<MANUAL:verla-public-asn>>

}

}

neighbor 172.31.0.1{

group "BGP-IPv4"

peer-as <<MANUAL:peer-asn>>

local-address *<<MANUAL:local-address>> # IP wan local*

import {

policy [*"import-from-<<MANUAL:provider>>-ipv4"*]

}

export {

policy ["export-from-<<MANUAL:provider>>-ipv4"]

}

}

group "BGP-IPv6" {

bfd-liveness true

split-horizon true

family {

ipv6 true

}

local-as {

as-number <<MANUAL:verla-public-asn>>

}

}

neighbor 172.31.0.1{

group "BGP-IPv6"

peer-as <<MANUAL:peer-asn>>

local-address *<<MANUAL:local-address>> # IP wan local*

import {

policy ["*import-from-<<MANUAL:provider>>-ipv6*"]

}

export {

policy [*"export-from-<<MANUAL:provider>>-ipv6"]*

}

}

}

nat {

outside {

pool *"<<MANUAL:public-residential>>"*{

admin-state enable

type large-scale

nat-group 1

watermarks {

high 90

low 70

}

large-scale {

subscriber-limit 128

deterministic {

port-reservation 503

}

}

address-range <<MANUAL:first-ip>>end <<MANUAL:last-ip>> {

}

}

}

}

aggregates { *#add all public and glogal addresses of verla*

aggregate <<MANUAL:subnet-public-address-ipv4>>{

}

aggregate <<MANUAL:subnet-global-address-ipv6>> {

}

}

}

}

commit

*# COMMANDS TO VERIFY*

show router <<MANUAL:service-id>> interface

ping <<MANUAL:ip-remote>> router-instance "<<MANUAL:service-name>>"

ping <<MANUAL:ip-remote>> router-instance "<<MANUAL:service-name>>"

show router <<MANUAL:service-id>>bgp summary

show router <<MANUAL:service-id>>bgp neighbor *<<MANUAL:ip-remote>>received-routes*

show router <<MANUAL:service-id>>bgp neighbor *<<MANUAL:ip-remote>>advertised-routes*

show router <<MANUAL:service-id>>route-table

## NAT Policy Configuration

configure global

service {

nat {

nat-policy *"<<MANUAL:residential>>"*{

description "BNG-CGNAT Integration"

pool {

router-instance *"<<MANUAL:vprn-id>>" # peering*

name "<<MANUAL:public-residential>>"

}

alg {

ftp true

pptp true

rtsp true

sip true

}

timeouts {

tcp {

established 1800

}

}

}

}

}

commit

## VPRN Residential (Inside) Configuration for BNG users

configure global

service {

vprn *"residential"*{

admin-state enable

description *"vprn residential users"*

service-id <<MANUAL:service-id>>

customer *1*

autonomous-system <<MANUAL:private-asn>>

nat {

inside {

large-scale {

nat44 {

max-subscriber-limit 128

destination-prefix 0.0.0.0/0 {

}

deterministic {

prefix-map <<MANUAL:subnet-private>> nat-policy "*residential*" {

admin-state enable

map 100.65.0.1 to 100.65.63.254{

first-outside-address 89.190.152.1

}

}

}

}

}

}

}

bgp-ipvpn {

mpls {

admin-state enable

route-distinguisher *"172.31.0.1:<<MANUAL:service-id>>"*

vrf-import {

policy ["*import-vprn-residential*"]

}

vrf-export {

policy ["*export-vprn-residential*"]

}

}

}

interface "dhcp-server" {

loopback true

ipv4 {

local-dhcp-server *"dhcpv4-residential"*

primary {

address <<MANUAL:dhcpv4-server-ip>>

prefix-length 32

}

}

ipv6 {

local-dhcp-server *"dhcpv6-residential"*

address <<MANUAL:dhcpv6-server-ip>> {

prefix-length 128

}

}

}

dhcp-server {

dhcpv4 *"dhcpv4-residential"*{

admin-state enable

pool-selection {

use-gi-address {

}

use-pool-from-client {

delimiter "|"

}

}

pool *"<<MANUAL:pool-name-ABC>>"*{

minimum-free {

percent 20

event-when-depleted true

}

options {

option dns-server {

ipv4-address [<<MANUAL:dns-ipv4-address>>]

}

option lease-time {

duration 86400

}

option lease-renew-time {

duration 43200

}

option lease-rebind-time {

duration 64800

}

}

subnet <<MANUAL:subnet>>{

options {

option subnet-mask {

ipv4-address [<<MANUAL:subnet-mask>>]

}

option default-router {

ipv4-address [100.65.0.1]

}

}

address-range *{{subnet+5}}* end <<MANUAL:subnet-end>> {

}

exclude-addresses *{{subnet+1}}* end *{{subnet+4}}* { }

}

}

*#[...] Add all pools*

}

dhcpv6 *"dhcpv6-residential"*{

admin-state enable

pool-selection {

use-link-address {

}

use-pool-from-client {

}

}

pool *"<<MANUAL:pool-name-ABC>>"*{

delegated-prefix {

minimum 64

}

options {

option dns-server {

ipv6-address [<<MANUAL:dns-ipv6-address>>]

}

}

prefix <<MANUAL:subnet-wan-ipv6>>{

valid-lifetime 86400

renew-time 43200

rebind-time 64800

prefix-type {

pd false

}

}

prefix <<MANUAL:subnet-pd-ipv6>>{

valid-lifetime 86400

renew-time 43200

rebind-time 64800

prefix-type {

wan-host false

}

}

exclude-prefix *{{subnet-wan-ipv6+1}}*/128 { }

}

*#[...] Add all pools*

}

}

subscriber-interface *"residential"*{

fwd-service *"wholesale"*

fwd-subscriber-interface *"subscriber-interface-wholesale"*

wan-mode mode128

ipv4 {

allow-unmatching-subnets true

address *{{subnet+1}}* {

prefix-length 24

}

*#[...] Add all subnets*

dhcp {

server [<<MANUAL:ipv4-dhcp-server>>]

proxy-server {

admin-state enable

}

lease-populate {

max-leases *131071*

}

}

}

ipv6 {

allow-unmatching-prefixes true

prefix <<MANUAL:subnet-wan-ipv6>> {

host-type wan

}

*#[...] Add all subnets*

prefix <<MANUAL:subnet-pd-ipv6>>{

}

*#[...] Add all subnets*

dhcp6 {

pd-managed-route {

}

relay {

admin-state enable

server [<<MANUAL:ipv6-dhcp-server>>]

}

proxy-server {

admin-state enable

}

}

router-advertisements {

admin-state enable

options {

managed-configuration true

}

}

}

}

}

}

commit

*# COMMANDS TO VERIFY*

show router <<MANUAL:vprn-id>> interface

ping 172.31.0.1router-instance "<<MANUAL:vprn-name>>"

show router <<MANUAL:vprn-id>>route-table

## VPRN Enterprise Configuration for BNG users

configure global

service {

vprn *"enterprise"* {

admin-state enable

service-id <<MANUAL:service-id>>

customer "1"

bgp-ipvpn {

mpls {

admin-state enable

route-distinguisher *"172.31.0.1:<<MANUAL:service-id>>"*

vrf-import {

policy ["*import-vprn-enterprise*"]

}

vrf-export {

policy ["*export-vprn-enterprise*"]

}

}

}

interface "dhcp-server" {

loopback true

ipv4 {

local-dhcp-server *"dhcpv4-enterprise"*

primary {

address <<MANUAL:dhcpv4-server-ip>>

prefix-length 32

}

}

}

dhcp-server {

dhcpv4 *"dhcpv4-enterprise"*{

admin-state enable

pool-selection {

use-gi-address {

}

use-pool-from-client {

delimiter "|"

}

}

pool *"<<MANUAL:pool-name-ABC>>"*{

minimum-free {

percent 20

event-when-depleted true

}

options {

option dns-server {

ipv4-address [<<MANUAL:dns-ipv4-address>>]

}

option lease-time {

duration 86400

}

option lease-renew-time {

duration 43200

}

option lease-rebind-time {

duration 64800

}

}

subnet <<MANUAL:subnet>>{

options {

option subnet-mask {

ipv4-address [<<MANUAL:subnet-mask>>]

}

option default-router {

ipv4-address [100.65.0.1]

}

}

address-range *{{subnet+5}}* end <<MANUAL:subnet-end>> {

}

exclude-addresses *{{subnet+1}}* end *{{subnet+4}}* { }

}

}

*#[...] Add all pools*

}

}

subscriber-interface *"enterprise"*{

fwd-service *"wholesale"*

fwd-subscriber-interface *"subscriber-interface-wholesale"*

wan-mode mode128

ipv4 {

allow-unmatching-subnets true

address *{{subnet+1}}* {

prefix-length<<MANUAL:mask>>

}

*#[...] Add all subnets*

dhcp {

server [<<MANUAL:ipv4-dhcp-server>>]

proxy-server {

admin-state enable

}

lease-populate {

max-leases *131071*

}

}

}

}

}

}

commit

## VPRN Pyme-Premium Configuration for BNG users

configure global

service {

vprn *"pyme-premium"* {

admin-state enable

service-id <<MANUAL:service-id>>

customer "1"

bgp-ipvpn {

mpls {

admin-state enable

route-distinguisher *"172.31.0.1:<<MANUAL:service-id>>"*

vrf-import {

policy ["*import-vprn-pyme-premium*"]

}

vrf-export {

policy ["*export-vprn-pyme-premium*"]

}

}

}

interface "dhcp-server" {

loopback true

ipv4 {

local-dhcp-server *"dhcpv4-pyme-premium"*

primary {

address <<MANUAL:dhcpv4-server-ip>>

prefix-length 32

}

}

}

dhcp-server {

dhcpv4 *"dhcpv4-pyme-premium"*{

admin-state enable

pool-selection {

use-gi-address {

}

use-pool-from-client {

delimiter "|"

}

}

pool *"<<MANUAL:pool-name-ABC>>"*{

minimum-free {

percent 20

event-when-depleted true

}

options {

option dns-server {

ipv4-address [<<MANUAL:dns-ipv4-address>>]

}

option lease-time {

duration 86400

}

option lease-renew-time {

duration 43200

}

option lease-rebind-time {

duration 64800

}

}

subnet <<MANUAL:subnet>>{

options {

option subnet-mask {

ipv4-address [<<MANUAL:subnet-mask>>]

}

option default-router {

ipv4-address [100.65.0.1]

}

}

address-range *{{subnet+5}}* end <<MANUAL:subnet-end>> {

}

exclude-addresses *{{subnet+1}}* end *{{subnet+4}}* { }

}

}

*#[...] Add all pools*

}

}

subscriber-interface *"pyme-premium"*{

fwd-service *"wholesale"*

fwd-subscriber-interface *"subscriber-interface-wholesale"*

wan-mode mode128

ipv4 {

allow-unmatching-subnets true

address *{{subnet+1}}* {

prefix-length<<MANUAL:mask>>

}

*#[...] Add all subnets*

dhcp {

server [<<MANUAL:ipv4-dhcp-server>>]

proxy-server {

admin-state enable

}

lease-populate {

max-leases *131071*

}

}

}

}

}

}

commit

# Detailed Configuration NE

Here all the scripts applied for each NE

|  |  |
| --- | --- |
| **ACTIVITY** | **ATTACHED Script** |
| BOG-MDL-BR-NK-001 | ![](data:image/x-emf;base64...) |

**END OF DOCUMENT**
