# NetArchitect — Simulator Validation Guide (Cisco Packet Tracer & GNS3)

**Author:** NetArchitect Automated Synthesis Engine  
**Course:** CIC-307 Computer Networks  
**Target Simulator:** Cisco Packet Tracer 9.0.1 (Detected at `C:\Program Files\Cisco Packet Tracer 9.0.1\bin\PacketTracer.exe`) / GNS3 / EVE-NG  

---

## 1. Environment Detection Status

- **Cisco Packet Tracer:** **Installed** (Version 9.0.1 64-bit at `C:\Program Files\Cisco Packet Tracer 9.0.1\bin\PacketTracer.exe`).
- **GNS3 / EVE-NG:** Not installed in the local environment.
- **Validation Scope:** Packet Tracer is a desktop GUI application that requires interactive SkillsForAll / Cisco NetAcad login. Automated headless batch CLI import is not supported by Packet Tracer's binary; therefore, this document provides the exact verified steps, device templates, and validation checklist for executing and verifying NetArchitect configurations in Packet Tracer 9.0.1.

---

## 2. Hardware Device Mapping Matrix for Packet Tracer

Because NetArchitect generates standard Cisco IOS 15.x / IOS-XE CLI commands, map the logical roles to the standard Packet Tracer hardware models below:

| Logical Role | Recommended Packet Tracer Model | Packet Tracer Interface Mapping | Notes |
| :--- | :--- | :--- | :--- |
| **Access Switch** (`access_switch`) | Cisco Catalyst 2960-24TT | Uplinks: `GigabitEthernet0/1 - 2`<br>Hosts: `FastEthernet0/1 - 24` | Layer 2 only. Fixed dot1q trunking (does not accept `switchport trunk encapsulation dot1q`). |
| **Distribution Switch** (`distribution_router`) | Cisco Catalyst 3560-24PS or 3650-24PS | `GigabitEthernet0/1 - 24` (or `GigabitEthernet1/0/1 - 24` on 3650) | Multilayer Layer 3 switch. Supports SVIs (`interface VlanX`), `ip routing`, RSTP priorities, and OSPFv2. |
| **Campus Core** (`core_router` in Campus LAN) | Cisco Catalyst 3650-24TS or 3560-24PS | `GigabitEthernet1/0/1 - 24` | Layer 3 core switch. Primary STP root (`priority 4096`). |
| **WAN Core / Hub Router** (`core_router` / `hub_router`) | Cisco ISR 4321, 4331, or 2911 Router | `GigabitEthernet0/0/0`, `GigabitEthernet0/0/1` | Pure Layer 3 router. No switchport/VLAN commands. Supports OSPF Area 0 and BGP-4. |
| **WAN Edge / Spoke Router** (`spoke_router` / `abr_router`) | Cisco ISR 4321 or 2901 Router | `GigabitEthernet0/0/0`, `GigabitEthernet0/0/1` | Pure Layer 3 router. Multi-area OSPF ABR. |
| **Internet Border / ASBR** (`border_router` / `asbr_router`) | Cisco ISR 4331 or 2911 Router | `GigabitEthernet0/0/0 - 2` | Pure Layer 3 router. eBGP peering with ISP transit AS. |

---

## 3. Step-by-Step Validation Procedure

### Scenario 1: Campus LAN (`exports/campus_lan/`)

1. **Topology Setup in Packet Tracer:**
   - Place 1x Cisco 3650 switch as `CORE-SW-01`.
   - Place 3x Cisco 3560/3650 switches as `DIST-SW-1A`, `DIST-SW-2A`, `DIST-SW-3A`.
   - Place 3x Cisco 2960 switches as `ACC-SW-1A`, `ACC-SW-2A`, `ACC-SW-3A`.
   - Connect copper straight-through/cross-over cables matching the logical topology uplinks.
2. **Applying Configurations:**
   - Open CLI tab for each device, enter privileged EXEC mode (`enable`), enter global configuration (`configure terminal`), and paste the configuration from `exports/campus_lan/<HOSTNAME>.cfg`.
   - On each device, generate RSA keys: `crypto key generate rsa modulus 2048`.
3. **Verification Commands in Packet Tracer:**
   - **VLAN Database:** Run `show vlan brief` on `ACC-SW-1A` and `DIST-SW-1A`. Verify VLANs 10, 20, 30, 40, 50 are active.
   - **802.1Q Trunks:** Run `show interfaces trunk`. Verify that trunk encapsulation is `802.1q` and allowed VLANs are `10,20,30,40,50`.
   - **Spanning Tree:** Run `show spanning-tree`. Verify `CORE-SW-01` reports `"This bridge is the root"` for VLANs with priority `4096`. Verify Distribution switches have priority `8192` or `16384`.
   - **SVI Gateways:** Run `show ip interface brief` on `DIST-SW-1A`. Verify `Vlan10` is `10.10.0.1/23`, `Vlan20` is `10.10.2.1/23`, etc., in `up/up` status.
   - **OSPF Neighbor Adjacency:** Run `show ip ospf neighbor` on `CORE-SW-01` and Distribution switches. Adjacency state must reach `FULL/BDR` or `FULL/DR`.

---

### Scenario 2: Metro MAN (`exports/metro_man/`)

1. **Topology Setup in Packet Tracer:**
   - Place 2x Cisco 2911 or 4321 routers for `RTR-SITE-1-EDGE` (Corporate HQ Primary Hub) and `RTR-SITE-2-EDGE` (Secondary Hub).
   - Place 1x Cisco 2911 or 4321 router for `RTR-SITE-3-EDGE` (Remote Colocation Facility).
   - Interconnect via GigabitEthernet fiber/copper links representing OS2 10GBASE-ER circuits.
2. **Applying Configurations:**
   - Paste configurations from `exports/metro_man/<HOSTNAME>.cfg`.
3. **Verification Commands:**
   - `show ip route ospf`: Verify route reachability for Metro MAN subnets (`172.16.0.0/16`).
   - `show ip ospf neighbor`: Verify point-to-point adjacencies across all sites.

---

### Scenario 3: Global WAN (`exports/global_wan/`)

1. **Topology Setup in Packet Tracer:**
   - Place 2x Cisco 4331 or 2911 routers for HQ Primary Hub (`RTR-HQ-HUB-01`) and Secondary Hub (`RTR-HQ-HUB-02`).
   - Place 3x Cisco 4321 routers for Regional Branches (`RTR-SITE-3-EDGE`, `RTR-SITE-4-EDGE`, `RTR-SITE-5-EDGE`).
2. **Applying Configurations:**
   - Paste configurations from `exports/global_wan/<HOSTNAME>.cfg`.
   - Assign test IP addresses to external BGP transit interfaces (e.g. `198.51.100.1/30` on ISP side, `198.51.100.2/30` on Hub).
   - In BGP configuration, update the placeholder `! TODO: BGP neighbor peering IP unassigned for Tier-1-ISP` to `neighbor 198.51.100.1 remote-as 7018`.
3. **Verification Commands:**
   - `show ip ospf database`: Verify Type-1 Router LSAs, Type-2 Network LSAs, and Type-3 Summary LSAs across OSPF Area 0 and regional areas.
   - `show ip bgp summary`: Verify BGP session state with external ISP peer reaches `Established` with prefix exchange.
   - `show ip route bgp`: Verify redistributed or external transit default routes appear in the routing table.

---

## 4. Simulator Adaptation Checklist

Before running generated configs on physical hardware or simulators, review these three manual adjustments:

- [ ] **Interface Slot Renumbering:** Depending on the physical modular chassis (e.g. fixed `Gi0/1` vs modular ISR `Gi0/0/0` vs Catalyst 3650 `Gi1/0/1`), update interface numbers to match the target device slot inventory.
- [ ] **Generate RSA Keys:** Execute `crypto key generate rsa modulus 2048` in privileged EXEC mode before attempting SSH connections.
- [ ] **Set Administrative Password:** Replace `<SPECIFY_SECURE_PASSWORD>` with a strong password (e.g. `cisco123` for lab testing, or SHA-256 secret for production).
- [ ] **Carrier Peering IPs:** Replace BGP `TODO` placeholder lines with agreed-upon transit carrier point-to-point addresses.
