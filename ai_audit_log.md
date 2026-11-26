# NetArchitect — AI Engineering Audit Log & Packet-Flow Analysis

**Course:** CIC-307 Computer Networks  
**Project:** NetArchitect — Automated Network Design & Cisco IOS Configuration Generator  
**Document Purpose:** Academic accountability log documenting actual AI-assisted networking mistakes discovered and corrected during development, followed by a formal end-to-end packet-flow analysis.

---

## Part 1: Documented AI-Generated Networking Mistakes

During the automated synthesis and refactoring of NetArchitect's recommendation engines, several critical technical networking errors were introduced by AI code generation. These errors were captured during independent source code audits and test execution. Below are four genuine, uninvented incidents from this project's git and conversation history.

---

### Incident 1: Omission of ABR, ASBR, and Border Router Roles in Cisco IOS Generation

- **Original AI Suggestion / Implementation:**
  In `backend/app/engines/config_engine.py` (lines 175–192, 313–360), the AI synthesized device classification flags using a rigid, incomplete subset of the `NodeRole` enumeration:
  ```python
  is_access_sw = device.role == NodeRole.ACCESS_SWITCH
  is_dist_sw = device.role == NodeRole.DISTRIBUTION_ROUTER
  is_core = device.role in (NodeRole.CORE_ROUTER, NodeRole.HUB_ROUTER)
  is_spoke = device.role == NodeRole.SPOKE_ROUTER
  is_cloud = device.role == NodeRole.CLOUD_GATEWAY
  ```
  And then checked:
  ```python
  if is_dist_sw or is_core or is_spoke:
      sys_cmds.append("ip routing")
  ...
  elif is_core or is_spoke:
      # emit routed interface interconnects
  ...
  if routing and (is_core or is_dist_sw or is_spoke):
      # emit router ospf <id>
  ```
- **Why It Was Wrong (Networking Analysis):**
  The topology engine defines 9 node roles in `NodeRole`, including `ABR_ROUTER` (Area Border Router), `ASBR_ROUTER` (Autonomous System Boundary Router), and `BORDER_ROUTER`. In OSPF hierarchical routing (RFC 2328), an ABR is the most critical routing element: it connects non-backbone areas to the Area 0 backbone, maintains separate Link-State Databases (LSDBs) per area, runs Dijkstra's algorithm for each area, and generates Type-3 Summary LSAs.
  Because `ABR_ROUTER`, `ASBR_ROUTER`, and `BORDER_ROUTER` matched none of the AI's boolean flags:
  1. No `ip routing` was enabled.
  2. Routed interfaces (`no switchport`) were omitted.
  3. The `router ospf` stanza was completely suppressed.
  The resulting Cisco IOS configuration for an ABR contained only a hostname, a management ACL, and console lines—rendering the router completely dead in the network forwarding plane.
- **How Discovered:**
  During test execution, `backend/tests/test_config.py::test_ospf_configuration_multi_area_abr` failed with:
  `AssertionError: assert 'router ospf 10' in raw`
- **Correction Implemented:**
  Replaced fragmented checks with unified Layer 3 capability classifications:
  ```python
  is_layer3 = is_dist_sw or is_core or is_spoke or is_abr or is_asbr or is_border or is_cloud
  is_routed_router = is_spoke or is_abr or is_asbr or is_border or is_cloud or (is_core and request.scenario_type != ScenarioType.CAMPUS_LAN)
  ```
  `is_layer3` now governs `ip routing` and OSPF dynamic routing; `is_routed_router` governs routed point-to-point interface commands.
- **Testing & Verification:**
  Verified via `test_ospf_configuration_multi_area_abr` and new test `test_asbr_and_border_router_handling`, both passing with full OSPF Area 0 and regional area network statements.

---

### Incident 2: Layer 2 VLAN Databases and Spanning Tree Generated on Pure Layer 3 Routers

- **Original AI Suggestion / Implementation:**
  In `backend/app/engines/config_engine.py` (lines 202, 218–230):
  ```python
  if (is_access_sw or is_dist_sw or is_core) and vlans:
      # emitted: vlan 10, name ENGINEERING...
  if (is_access_sw or is_dist_sw or is_core) and request.enable_rstp:
      if is_core:
          stp_cmds.append(f"spanning-tree vlan {vlan_ids_str} priority 4096")
  ```
- **Why It Was Wrong (Networking Analysis):**
  In WAN backbones (`global_wan`) and enterprise edge sites, core and hub devices are pure Layer 3 routers (e.g. Cisco ISR 4000, ASR 1000, Catalyst 8300).
  Spanning Tree Protocol (IEEE 802.1D / IEEE 802.1w Rapid-PVST+) is exclusively a **Layer 2 bridged Ethernet loop prevention mechanism** designed to block redundant switch ports in a broadcast domain. Pure Layer 3 routers terminate broadcast domains at every physical interface; they forward packets based on IP destination lookups in the FIB/RIB (Layer 3), not Ethernet frame MAC address flooding (Layer 2).
  Executing `spanning-tree mode rapid-pvst` or `spanning-tree vlan 10 priority 4096` on a pure Cisco IOS router console is rejected immediately with:
  `% Invalid input detected at '^' marker`
- **How Discovered:**
  Flagged as High Severity during the Phase 7 Independent Technical Audit.
- **Correction Implemented:**
  Restricted Layer 2 commands exclusively to switches:
  ```python
  is_switch = is_access_sw or is_dist_sw or (is_core and request.scenario_type == ScenarioType.CAMPUS_LAN)
  ```
  Pure routers (`is_routed_router`) are excluded from both the VLAN database section and the Spanning Tree section.
- **Testing & Verification:**
  Added unit test `test_pure_layer3_router_omits_vlan_database_and_spanning_tree` in `backend/tests/test_config.py`, asserting that `vlan` and `spanning-tree` never appear in configurations generated for WAN core or branch routers.

---

### Incident 3: Silent IP Fabrication of BGP Neighbor Peering Addresses (`192.0.2.{n_idx}`)

- **Original AI Suggestion / Implementation:**
  In `backend/app/engines/config_engine.py` (line 400):
  ```python
  for n_idx, neighbor in enumerate(routing.bgp_design.neighbors, start=1):
      peer_ip = neighbor.peer_ip or f"192.0.2.{n_idx}"
      bgp_cmds.extend([
          f" neighbor {peer_ip} remote-as {neighbor.remote_asn}",
          f" neighbor {peer_ip} description {neighbor.peer_name}",
      ])
  ```
- **Why It Was Wrong (Networking Analysis):**
  When external autonomous transit is recommended, the internal routing engine does not know the ISP's carrier peering IP (this is assigned out-of-band by the transit provider, typically across a `/30` or `/31` point-to-point interconnect).
  The AI silently defaulted missing peer IPs to `192.0.2.{n_idx}` (from RFC 5737 TEST-NET-1) without any warning or inline comment.
  In production, a Cisco router configured with `neighbor 192.0.2.1 remote-as 7018` will initiate TCP SYN packets (port 179) toward `192.0.2.1`. Because TEST-NET-1 is non-routable on the public Internet (RFC 5737 Section 3), the BGP FSM (Finite State Machine) remains trapped indefinitely in the `Connect` or `Active` state. Silently inventing addresses violates NetArchitect's primary rule: **Zero Hallucinated Values**.
- **How Discovered:**
  Discovered during Data Integrity tracing in the Phase 7 Independent Technical Audit.
- **Correction Implemented:**
  Removed the fallback string. When `peer_ip` is `None`, the engine emits an explicit, non-executable TODO comment and appends an engineering warning:
  ```text
  ! TODO: BGP neighbor peering IP unassigned for Tier-1-Transit (Remote AS: 7018)
  ! Production deployment requires specifying: neighbor <PEER_IP> remote-as 7018
  ```
- **Testing & Verification:**
  Verified with `test_bgp_missing_peer_ip_emits_todo_placeholder_and_warning` in `backend/tests/test_config.py`.

---

### Incident 4: Premature SSH Transport Enforcement Leading to Management Lockout

- **Original AI Suggestion / Implementation:**
  In `backend/app/engines/config_engine.py` (lines 443–448):
  ```text
  line con 0
   exec-timeout 15 0
   logging synchronous
  line vty 0 4
   transport input ssh
   exec-timeout 15 0
   access-class VTY_MGMT_ACCESS in
  ```
- **Why It Was Wrong (Networking Analysis):**
  In Cisco IOS / IOS-XE, the SSH daemon cannot start without two prerequisites:
  1. An RSA cryptographic key pair in NVRAM (`crypto key generate rsa modulus 2048`).
  2. A local database user or AAA authentication method.
  Enforcing `transport input ssh` without generating RSA keys causes Cisco IOS to drop all incoming TCP port 22 connections. Furthermore, without `login local` and without an administrative account (`username admin privilege 15 secret ...`), the VTY lines fail to authenticate incoming sessions (`% Password required, but none set`).
  Additionally, configuring only `line vty 0 4` left lines `5 15` unconfigured, creating an unhardened gap.
- **How Discovered:**
  Identified in Section 2 (Cisco IOS Command Validity) of the Phase 7 Independent Audit.
- **Correction Implemented:**
  Updated the generator to:
  1. Emit `ip ssh version 2`.
  2. Emit an actionable prompt: `! Note: Execute 'crypto key generate rsa modulus 2048' in privileged EXEC mode to generate host keys.`
  3. Emit an explicit placeholder credential: `username admin privilege 15 secret <SPECIFY_SECURE_PASSWORD>`.
  4. Expand line hardening to `line vty 0 15` with `login local`.
- **Testing & Verification:**
  Verified with `test_ssh_hardening_and_vty_range_coverage` in `backend/tests/test_config.py`.

---

## Part 2: End-to-End Packet-Flow Analysis

This packet-flow analysis traces an Ethernet frame and IPv4 packet through a representative NetArchitect deployment: **Campus LAN Scenario** (Building 1 Client to Data Center Server).

```
[Host-A: 10.10.1.15/26] (VLAN 10)
        │
        ▼ (Access Port: GigabitEthernet0/10, Access VLAN 10)
[Access Switch: acc-sw-1a]
        │
        ▼ (802.1Q Trunk: GigabitEthernet0/1, Allowed VLANs: 10,20)
[Distribution Switch: dist-sw-1a] (Layer 3 Multilayer Switch)
        │ (SVI Vlan10: 10.10.1.1 ──> L3 IP Lookup ──> OSPF Area 0 SPF)
        ▼ (Routed Interconnect: GigabitEthernet0/1, 10 Gbps)
[Core Switch / Router: core-sw-01] (OSPF Backbone Area 0)
        │ (L3 Routing ──> Next-Hop: dist-sw-2a)
        ▼
[Data Center Distribution: dist-sw-2a]
        │ (SVI Vlan20: 10.10.2.1 ──> ARP / FIB)
        ▼ (Access Port: VLAN 20)
[Server-B: 10.10.2.15/27] (VLAN 20)
```

### 1. Source Host Transmission Decision
- **Source Node:** Host-A (`10.10.1.15`, Subnet Mask `255.255.255.192` [`/26`]).
- **Destination Node:** Server-B (`10.10.2.15`, Subnet Mask `255.255.255.224` [`/27`]).
- **Subnet Comparison:** Host-A computes the bitwise AND of destination `10.10.2.15` and its own mask `255.255.255.192` resulting in `10.10.2.0`, which does NOT match Host-A's local subnet ID `10.10.1.0`.
- **Gateway ARP Lookup:** Host-A determines the destination is off-subnet. It targets its configured default gateway `10.10.1.1`.
- If gateway MAC is not in ARP cache, Host-A broadcasts an ARP Request: `Who has 10.10.1.1? Tell 10.10.1.15`.

### 2. Access Layer Switch Ingress & 802.1Q Tagging
- **Device:** Access Switch `acc-sw-1a`.
- **Ingress Port:** `GigabitEthernet0/10` configured with `switchport mode access` and `switchport access vlan 10`.
- **Forwarding:** The switch learns Host-A's MAC on port `GigabitEthernet0/10` in VLAN 10's MAC forwarding table (CAM table).
- **Trunk Egress:** The destination gateway resides on the distribution tier. The frame is forwarded over uplink port `GigabitEthernet0/1`. Because `GigabitEthernet0/1` is an 802.1Q trunk (`switchport mode trunk`), the switch inserts a 4-byte IEEE 802.1Q header with **VLAN ID = 10** (TPID `0x8100`, Priority `0`, VID `10`).

### 3. Distribution Layer Inter-VLAN Routing (SVI Termination)
- **Device:** Distribution Switch `dist-sw-1a`.
- **Trunk Ingress:** Frame arrives on trunk `GigabitEthernet1/0/1`. The 802.1Q tag (`VID 10`) matches the allowed VLAN list (`switchport trunk allowed vlan 10,20`).
- **L3 SVI Ingress:** Frame matches the virtual MAC address of Switched Virtual Interface `interface Vlan10` (`10.10.1.1 255.255.255.192`).
- **L2 De-encapsulation:** Switch strips the Layer 2 Ethernet header and examines the IPv4 packet payload.
- **TTL Decrement & Routing Table Lookup:**
  - IP header TTL is decremented by 1 (e.g. 64 -> 63); checksum is recomputed.
  - Forwarding Information Base (FIB) lookup for destination `10.10.2.15`.
  - The routing table contains an OSPF inter-area or intra-area route for `10.10.2.0/27` learned via OSPF Area 0 from `core-sw-01` with next-hop IP `10.255.0.1` over routed interface `GigabitEthernet0/1`.

### 4. Core Router Backbone Transit (OSPF Area 0)
- **Device:** Campus Core `core-sw-01`.
- **OSPF Process:** Running OSPF Process 1 in Area 0 (`router ospf 1`). Both distribution switches are adjacent over routed point-to-point interconnects (`no switchport`).
- **SPF Tree Lookup:** `core-sw-01` consults its shortest-path tree computed by Dijkstra's algorithm. It forwards the packet toward `dist-sw-2a` (Data Center Distribution).

### 5. Destination Distribution & Final Delivery
- **Device:** Distribution Switch `dist-sw-2a`.
- **Direct Route Match:** `dist-sw-2a` owns `interface Vlan20` with IP `10.10.2.1/27`. Destination `10.10.2.15` matches its directly connected subnet (`10.10.2.0/27`).
- **ARP Resolution:** `dist-sw-2a` consults its ARP table for `10.10.2.15`. If absent, it broadcasts an ARP request on VLAN 20.
- **Layer 2 Encapsulation:** `dist-sw-2a` encapsulates the packet into an Ethernet frame:
  - Destination MAC: Server-B's physical MAC address.
  - Source MAC: SVI Vlan20's virtual MAC address.
  - EtherType: `0x0800` (IPv4).
- **Delivery:** Forwarded out the access port to Server-B. Server-B receives the frame, validates the destination MAC, decapsulates IPv4, and delivers the payload to the listening application socket.

---

## Part 3: Faculty Review Notes & Integrity Attestation

- **Authenticity:** All four documented failure incidents correspond directly to lines of code present in `backend/app/engines/config_engine.py` prior to the Phase 7 audit corrections.
- **Deterministic Synthesis:** NetArchitect produces deterministic, mathematically verified configurations. No generative LLM is invoked during configuration synthesis.
- **Illustrative Placeholders:** Where real-world parameters (such as BGP carrier transit IPs or physical hardware switch port densities) are unspecified by scenario presets, NetArchitect emits explicit TODO comments rather than inventing fictional networking parameters.
