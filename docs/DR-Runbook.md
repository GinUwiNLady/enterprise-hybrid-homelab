# Standard Operating Procedure: Site Router & Switch Refresh Cutover / DR Rollback

| Document ID | `SOP-NET-DR-004` | **Effective Date:** | 2026-11-15 |
| :--- | :--- | :--- | :--- |
| **Owner:** | Moira (Ware) Washington | **Applies To:** | HQ & Branch Cisco IOS / ASA Infrastructure |
| **Maintenance Window:** | Saturday 00:00 – 04:00 EST | **Max Rollback Trigger:** | T+120 Minutes (02:00 EST) |

---

## 1. Purpose & Scope
This runbook defines the step-by-step staging, cutover, validation, and emergency rollback procedures for replacing end-of-life Cisco distribution/access switches and WAN edge routers with minimal business disruption.

## 2. Pre-Cutover Checklist (T-24 Hours)
Complete all items prior to entering the maintenance window:
- [ ] **Configuration Staging:** Verify target startup configs match approved VLAN/VLSM design (`VLANs 10, 20, 30, 99`).
- [ ] **Automated Backup:** Run `python3 scripts/backup_configs.py` to archive golden `running-config` and `vlan.dat` files from legacy hardware.
- [ ] **Out-of-Band (OOB) Access:** Confirm console server / serial rollover cable connectivity to `HQ-RTR-01`, `HQ-RTR-02`, and `HQ-ASA`.
- [ ] **Physical Labeling:** Verify patch cables match `diagrams/port-mapping.csv` (uplinks, EtherChannel bundles, and WAN handoffs).
- [ ] **Stakeholder Notification:** Confirm maintenance ticket is approved and NOC/Help Desk escalation contacts are on standby.

---

## 3. Cutover Execution Steps

### Phase 1: Baseline Capture & Graceful Drain (00:00 – 00:30)
1. Execute pre-cutover health snapshot:
   ```bash
   python3 scripts/audit_interfaces.py --mode pre-cutover
   ```
2. Verify current HSRP Active/Standby roles and OSPF neighbor states:
   ```cisco
   show standby brief
   show ip ospf neighbor
   show crypto ipsec sa
   ```
3. Gracefully shift traffic away from the primary node (`HQ-RTR-01`) by lowering HSRP priority or shutting down downstream distribution trunks to force failover to `HQ-RTR-02`.

### Phase 2: Hardware Swap & Physical Cutover (00:30 – 01:30)
1. Power down legacy chassis and unrack hardware.
2. Mount pre-staged Cisco switch/router, connect redundant power supplies (Circuit A & Circuit B), and patch fiber/copper uplinks per `port-mapping.csv`.
3. Power on new hardware and verify POST completion via serial console.
4. Enable LACP EtherChannel port-channels (`Po1`) and 802.1Q trunk interfaces.

### Phase 3: Post-Cutover Validation Gates (01:30 – 02:00)
All validation checks below **must pass** before closing the change window:

| Gate | Validation Check | Cisco CLI Verification Command | Expected Result |
| :---: | :--- | :--- | :--- |
| **G1** | Interface & Trunk Status | `show interfaces trunk` / `show etherchannel summary` | All member ports `P` (bundled); VLANs forwarding |
| **G2** | OSPF Route Convergence | `show ip route ospf` | Full inter-site routing table populated |
| **G3** | HSRP Gateway Preemption | `show standby brief` | `HQ-RTR-01` Active (`Priority 110`); `HQ-RTR-02` Standby |
| **G4** | Site-to-Site IPsec VPN | `show crypto ikev2 sa` / `show crypto ipsec sa` | `READY` / `ACTIVE`; bidirectional packet encaps/decaps incrementing |
| **G5** | Dual-WAN Failover Test | Shut primary ISP interface (`Gi0/0`) briefly | IP SLA triggers floating static route; `< 3s` ping recovery |
| **G6** | DHCP & DNS Resolution | Client test on VLAN 10 & VLAN 20 | Valid IP lease received via `ip helper-address`; internal DNS resolves |

---

## 4. Emergency Disaster Recovery (DR) Rollback Procedure
**Rollback Trigger:** Execute immediately if any validation gate (`G1–G6`) remains unresolved at **02:00 EST** or if critical VoIP/application traffic experiences sustained packet loss (`> 1%`).

1. **Declare Rollback:** Notify Change Manager and field technician of rollback initiation.
2. **Isolate New Hardware:** Shut down uplink interfaces (`interface range Gi1/0/1 - 4`) on the newly installed switch/router to prevent Layer 2 loops or IP conflicts.
3. **Restore Legacy Hardware:** Re-patch WAN handoffs, trunk uplinks, and power to the legacy Cisco chassis.
4. **Verify Baseline Restoration:**
   - Run `show standby brief` and `show ip ospf neighbor` to confirm legacy adjacency.
   - Re-run `python3 scripts/audit_interfaces.py --mode rollback-verify` and compare diff against the `pre-cutover` snapshot.
5. **Document & Escalate:** Log exact failure symptoms, console outputs, and Syslog timestamps for post-incident Root Cause Analysis (RCA).

## 5. Post-Cutover Closeout
- Save running configurations across all modified devices (`write memory` / `copy running-config startup-config`).
- Run `python3 scripts/backup_configs.py` to commit new production baselines to Git.
- Update `diagrams/port-mapping.csv` and close the change ticket.
