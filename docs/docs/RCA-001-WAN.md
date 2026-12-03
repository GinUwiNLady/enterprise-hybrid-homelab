# Root Cause Analysis (RCA) Report: HQ Primary WAN Failover & IPsec Tunnel Flap

| Incident ID | `INC-2026-1042` | **Severity:** | SEV-2 (Degraded Redundancy / Brief Interruption) |
| :--- | :--- | :--- | :--- |
| **Date of Incident:** | 2026-10-18 | **Duration of Impact:** | 2 Minutes 40 Seconds (09:14 – 09:16 EST) |
| **Affected Systems:** | `HQ-ASA-01`, `HQ-RTR-01`, Branch IPsec VPN | **Author:** | Moira (Ware) Washington |

---

## 1. Executive Summary
On October 18, 2026, at 09:14 EST, the primary fiber circuit (`ISP1`) at HQ experienced severe upstream packet loss (`42%`), triggering an automated dual-WAN failover to the secondary circuit (`ISP2`). While outbound internet traffic failed over within 3 seconds via IP SLA tracking, the Site-to-Site IPsec VPN tunnel to the Remote Branch (`Site 2`) took **2 minutes and 40 seconds** to re-establish due to asymmetric NAT-Traversal (NAT-T) timers and stale IKEv2 Security Associations (SAs).

---

## 2. Incident Timeline (All Times EST)

| Time | Event / Action Taken |
| :--- | :--- |
| **09:14:02** | Upstream ISP1 carrier node experiences optical attenuation; ICMP loss reaches 42%. |
| **09:14:08** | `HQ-RTR-01` IP SLA Track 10 fails (3 consecutive missed probes); floating static route shifts default gateway to `ISP2`. |
| **09:14:10** | HQ outbound internet traffic resumes normally over `ISP2`. |
| **09:14:15** | Branch Office (`Site 2`) reports loss of access to HQ internal servers (`10.10.30.0/26`) and VoIP call drops. |
| **09:15:30** | Automated `ntfy.sh` / Syslog alert flags `IKEv2 SA Peer Unreachable` on `HQ-ASA-01`. |
| **09:16:42** | Dead Peer Detection (DPD) expires stale IKEv2 SA; Branch ASA renegotiates tunnel to `HQ-ASA-01` backup peer IP on `ISP2`. |
| **09:16:45** | Full inter-site routing and VoIP connectivity restored. |

---

## 3. Root Cause Analysis (5 Whys)
1. **Why did Branch-to-HQ traffic drop for 2m 40s?**  
   The Site-to-Site IPsec VPN tunnel remained bound to the degraded `ISP1` peer IP instead of failing over immediately to `ISP2`.
2. **Why did the VPN stay bound to `ISP1`?**  
   `ISP1` experienced partial packet loss (42%) rather than a hard physical link-down (`line protocol down`), so the interface remained `up/up`.
3. **Why didn't the Cisco ASA tear down the tunnel faster?**  
   IKEv2 Dead Peer Detection (DPD) was left at the default interval (`30 seconds` with `5 retries` = 150+ seconds before clearing stale SAs).
4. **Why wasn't this caught during initial deployment?**  
   Initial lab failover testing (`TC-01`) simulated a hard interface shutdown (`shutdown` on `Gi0/0`) rather than a brownout/partial packet loss condition.

---

## 4. Corrective & Preventive Actions (CAPA)

| Action ID | Corrective / Preventive Measure | Target Device(s) | Status |
| :--- | :--- | :--- | :---: |
| **CAPA-01** | Tuned IKEv2 Dead Peer Detection (DPD) to `10 seconds` interval with `2 retries` (`crypto ikev2 policy` / tunnel-group) to clear brownout SAs within 20 seconds. | `HQ-ASA-01`, `BR-ASA-01` | **Completed** |
| **CAPA-02** | Added IP SLA `threshold` and `frequency` tuning (probes every `2s`, threshold `500ms`) to trigger failover on latency/jitter brownouts, not just hard drops. | `HQ-RTR-01`, `HQ-RTR-02` | **Completed** |
| **CAPA-03** | Updated `TC-01` in `README.md` and `DR-Runbook.md` to include simulated packet-loss/brownout testing alongside physical link-pull tests. | Lab Documentation | **Completed** |

---

## 5. Verification & Lessons Learned
* **Validation:** Simulated 30% packet loss on `ISP1` using traffic shaping; IP SLA failover completed in **4 seconds** and IPsec VPN re-established on `ISP2` in **18 seconds** (down from 160 seconds).
* **Lesson Learned:** High-availability testing must validate both **hard failures** (unplugged cables/power loss) and **soft failures** (carrier brownouts/high latency) to ensure deterministic convergence.
