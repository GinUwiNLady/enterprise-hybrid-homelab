# Enterprise Hybrid-Cloud & Multi-Site Network Lab

![Cisco IOS](https://shields.io)
![Routing & Switching](https://shields.io)
![Security](https://shields.io)
![Automation](https://shields.io)

## Executive Overview
This repository documents the design, staging, security hardening, and operational validation of a **multi-site enterprise network lab**. Built to simulate real-world **Cisco hardware lifecycle refreshes**, **branch-to-HQ high availability**, and **Disaster Recovery (DR) cutovers**, this lab demonstrates end-to-end Layer 1–3 engineering, perimeter firewall administration, and Python-based network automation.

---

## Network Architecture & Topology

The topology simulates a dual-homed **Headquarters (HQ)** core/distribution environment connected to a **Remote Branch Site** and **Hybrid-Cloud Edge** via redundant ISP links and encrypted Site-to-Site IPsec VPN tunnels.

```mermaid
graph TD
    subgraph WAN["WAN / ISP Transport"]
        ISP1["ISP 1 (Primary Fiber)<br/>203.0.113.0/30"]
        ISP2["ISP 2 (Secondary LTE/Cable)<br/>198.51.100.0/30"]
    end

    subgraph HQ["HQ Campus Network (Site 1)"]
        ASA1["HQ Cisco ASA 5506-X<br/>Perimeter Firewall & IPsec VPN"]
        R1["HQ-RTR-01 (Active HSRP)<br/>OSPF Area 0 | IP SLA"]
        R2["HQ-RTR-02 (Standby HSRP)<br/>OSPF Area 0 | IP SLA"]
        DSW1["HQ-DIST-SW01<br/>Root Bridge (VLAN 10, 20)"]
        DSW2["HQ-DIST-SW02<br/>Root Bridge (VLAN 30, 99)"]
        ASW1["HQ-ACC-SW01<br/>802.1Q | Port Security | DHCP Snooping"]
    end

    subgraph BRANCH["Remote Branch Office (Site 2)"]
        BR_ASA["Branch Cisco ASA<br/>Site-to-Site IKEv2/AES-256"]
        BR_R1["BR-RTR-01<br/>Router-on-a-Stick / SVI"]
        BR_SW1["BR-ACC-SW01<br/>VLANs 40, 50, 99"]
    end

    ISP1 --- ASA1
    ISP2 --- ASA1
    ISP1 --- BR_ASA
    ASA1 -. "IPsec Site-to-Site VPN (IKEv2)" .- BR_ASA

    ASA1 --- R1
    ASA1 --- R2
    R1 <== "HSRP v2 Group 10 / OSPFv2" ==> R2

    R1 --- DSW1
    R1 --- DSW2
    R2 --- DSW1
    R2 --- DSW2

    DSW1 <== "LACP EtherChannel (Po1)" ==> DSW2
    DSW1 --- ASW1
    DSW2 --- ASW1

    BR_ASA --- BR_R1
    BR_R1 --- BR_SW1
```

---

## IPv4 VLSM Addressing & VLAN Matrix

Designed using Variable Length Subnet Masking (VLSM) to isolate user, voice, server, and management traffic while conserving address space across point-to-point transit links.

| Site | VLAN ID | Segment Name | Subnet / CIDR | HSRP / Virtual GW | DHCP / Helper | Purpose & Security Policy |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| **HQ** | `10` | Corporate Users | `10.10.10.0/24` | `10.10.10.1` | Centralized DHCP | Standard workstations; DAI & DHCP Snooping enabled |
| **HQ** | `20` | VoIP & VTC | `10.10.20.0/24` | `10.10.20.1` | Centralized DHCP | IP telephony & video endpoints; QoS trust boundary |
| **HQ** | `30` | Internal Servers | `10.10.30.0/26` | `10.10.30.1` | Static | Syslog, NTP, SNMP, and Netmiko automation jump host |
| **HQ** | `99` | Native / Mgmt | `10.10.99.0/27` | `10.10.99.1` | Static | Out-of-band SSHv2 management (ACL-restricted) |
| **Branch** | `40` | Branch Users | `10.20.40.0/24` | `10.20.40.1` | IP Helper → HQ | Branch endpoints routed over IPsec VPN |
| **Branch** | `50` | Branch Voice | `10.20.50.0/25` | `10.20.50.1` | IP Helper → HQ | Branch VoIP handsets |
| **Branch** | `99` | Branch Mgmt | `10.20.99.0/28` | `10.20.99.1` | Static | Branch infrastructure management |
| **Transit** | `N/A` | Core P2P Links | `172.16.0.0/30` | `N/A` | Static | OSPFv2 Area 0 point-to-point router interconnects |

---

## Core Engineering Implementations

### 1. Enterprise Switching & Layer 2 Security
* **VLAN Segmentation & Trunking:** Configured 802.1Q trunks across distribution and access switches with unused ports shut down and assigned to a blackhole VLAN.
* **Spanning Tree & Link Aggregation:** Tuned **Rapid PVST+** primary/secondary root bridges per VLAN for deterministic Layer 2 forwarding and bundled inter-switch uplinks using **LACP EtherChannel**.
* **Layer 2 Hardening:** Deployed **Port Security** (sticky MAC limiting), **DHCP Snooping** (trusted uplink enforcement), and **Dynamic ARP Inspection (DAI)** to mitigate rogue DHCP servers and ARP spoofing.

### 2. Dynamic Routing & First-Hop Redundancy
* **OSPFv2:** Configured single-area OSPFv2 (`Area 0`) across core and distribution routers with `passive-interface default` enabled on user-facing SVIs.
* **HSRP v2 & Dual-WAN Failover:** Implemented **HSRP v2** (`preempt` enabled) paired with **IP SLA** ICMP echo probes and object tracking to trigger automatic gateway and WAN failover upon upstream link degradation.

### 3. Perimeter Firewall & Site-to-Site IPsec VPN
* **Cisco ASA Stateful Inspection:** Segmented `inside` (Security Level 100), `dmz` (Security Level 50), and `outside` (Security Level 0) zones with granular extended ACLs and **NAT/PAT** overload.
* **Encrypted Branch Connectivity:** Built a Site-to-Site **IPsec VPN** utilizing **IKEv2**, **AES-256** encryption, **SHA-256** integrity, and **Diffie-Hellman Group 14** between HQ and Branch ASAs.

### 4. Centralized IP Services
* **DHCP Relay:** Configured `ip helper-address` on remote SVIs to forward broadcasts to the centralized HQ DHCP server.
* **Observability & Time Sync:** Standardized **NTP** synchronization across all nodes, forwarding device events to a centralized **Syslog** server and polling interface utilization via **SNMPv3**.

---

## Failover & Cutover Validation Test Matrix

Every hardware refresh or configuration change is validated against a standardized pre-/post-cutover test plan:

| Test ID | Failure / Cutover Scenario | Mechanism Tested | Expected Behavior | Measured Convergence | Status |
| :--- | :--- | :--- | :--- | :---: | :---: |
| **TC-01** | Primary ISP1 fiber cut | IP SLA + Floating Static Route | Traffic shifts to ISP2; IPsec tunnel re-establishes | `< 3.0 sec` | PASS |
| **TC-02** | `HQ-RTR-01` interface/power loss | HSRP v2 Interface Tracking | `HQ-RTR-02` assumes Active gateway role | `< 1.2 sec` | PASS |
| **TC-03** | Single EtherChannel member failure | LACP (802.3ad) | Remaining link carries traffic with zero packet drop | `< 0.5 sec` | PASS |
| **TC-04** | Unauthorized switch plugged into access port | BPDU Guard + Port Security | Port transitions to `err-disabled`; Syslog alert fired | Immediate | PASS |

---

## Network Automation (`Python / Netmiko`)

Located in `/scripts`, custom Python workflows eliminate manual CLI drift during staging and audits:
* `backup_configs.py`: Connects via SSH (`Netmiko`) to all Cisco IOS and ASA devices, pulls `show running-config`, timestamps files, and commits diffs to `/configs/backups/`.
* `audit_interfaces.py`: Parses `show ip interface brief`, `show hsrp brief`, and `show crypto ipsec sa` across sites to generate a pre- and post-cutover health report.
* `deploy_baseline.py`: Pushes standardized NTP, Syslog, SNMPv3, and SSHv2 hardening templates during switch/router staging.

---

## Repository Structure

```text
enterprise-hybrid-homelab/
├── configs/
│   ├── hq/                  # HQ-RTR-01, HQ-RTR-02, DSW01, DSW02, ASW01, HQ-ASA
│   └── branch/              # BR-RTR-01, BR-SW01, BR-ASA
├── diagrams/
│   ├── logical-topology.png # Layer 3 routing, OSPF, HSRP, and IPsec overlay
│   └── port-mapping.csv     # Rack elevation, patch panel, and interface matrix
├── docs/
│   ├── DR-Runbook.md        # Step-by-step Disaster Recovery & cutover rollback SOPs
│   └── RCA-001-WAN.md       # Formal Root Cause Analysis report template & incident log
├── scripts/
│   ├── backup_configs.py    # Automated Netmiko running-config backup utility
│   ├── audit_interfaces.py  # Post-cutover HSRP/OSPF/VPN verification script
│   └── requirements.txt     # Python dependencies (netmiko, paramiko, textfsm)
└── README.md
```

---

## Author
**Moira (Ware) Washington**  
*A.A.S. Cybersecurity & IT Management (Network Administration Minor) | CompTIA Network+, Security+, A+ | CCNA Candidate*  
[LinkedIn](https://www.linkedin.com/in/livginuwin) • [Credly](https://www.credly.com/users/moira-washington/badges/credly)
