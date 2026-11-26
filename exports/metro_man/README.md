# NetArchitect — Metro MAN Configuration Export Set

## Scenario Profile
- **Title:** Metro MAN
- **Category:** Metropolitan Area Network
- **Scale:** 3 Sites (HQ + 2 Colocation Facilities), 450 Endpoints
- **Interconnect Reach:** Up to 35 km (10GBASE-ER OS2 Single-Mode Fiber)
- **Root Network Plan:** 172.16.0.0/16 (4 subnets)

## Devices Generated (3 total)
- `RTR-SITE-1-EDGE.cfg`: RTR-SITE-1-EDGE (Role: core_router, Tier: core)
- `RTR-SITE-2-EDGE.cfg`: RTR-SITE-2-EDGE (Role: core_router, Tier: core)
- `RTR-SITE-3-EDGE.cfg`: RTR-SITE-3-EDGE (Role: core_router, Tier: core)

## Key Architectural Decisions
1. **Optical Media:** OS2 Single-Mode Fiber with 10GBASE-ER optics (1550 nm laser) to meet the 15–35 km span.
2. **Topology:** Dual-Homed Resilient Star with primary and secondary core hub routers.
3. **Routing:** Low-latency OSPFv2 area design.
4. **Security & Management:** Hardened VTY 0-15 lines with SSHv2 enforcement and local authentication.

## Configuration Assumptions & Placeholders
- **Illustrative Router IDs:** 10.255.0.X format requires explicit loopback interface assignment prior to production deployment.
- **Physical Carrier Circuits:** Routed interconnects (`no switchport`) represent logical carrier Ethernet circuits.
