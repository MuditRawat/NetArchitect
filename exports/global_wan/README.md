# NetArchitect — Global WAN Configuration Export Set

## Scenario Profile
- **Title:** Global WAN
- **Category:** Wide Area Network & Cloud
- **Scale:** 5 Distributed Sites (4 International Cities + 1 Cloud VPC), 2000 Endpoints
- **Root Network Plan:** 10.0.0.0/12 (5 subnets)

## Devices Generated (5 total)
- `RTR-HQ-HUB-01.cfg`: RTR-HQ-HUB-01 (Role: hub_router, Tier: core)
- `RTR-HQ-HUB-02.cfg`: RTR-HQ-HUB-02 (Role: hub_router, Tier: core)
- `RTR-SITE-3-EDGE.cfg`: RTR-SITE-3-EDGE (Role: spoke_router, Tier: wan_edge)
- `RTR-SITE-4-EDGE.cfg`: RTR-SITE-4-EDGE (Role: spoke_router, Tier: wan_edge)
- `RTR-SITE-5-EDGE.cfg`: RTR-SITE-5-EDGE (Role: spoke_router, Tier: wan_edge)

## Key Architectural Decisions
1. **Pure Layer 3 Isolation:** WAN Hub and Spoke routers do NOT receive Layer 2 switchport, VLAN database, or Spanning Tree commands.
2. **Multi-Area OSPF:** Area 0 backbone connects regional ABRs and Hub routers.
3. **BGP Exterior Gateway Routing:** BGP-4 (Local ASN 65001) peers with external transit provider (Remote AS 7018) with mutual OSPF redistribution.
4. **Zero-Hallucination BGP:** Unassigned carrier peering IPs emit explicit `! TODO:` comments rather than fabricated test IP addresses.
5. **Security:** Management access restricted via standard ACL and VTY lines 0-15 secured with SSHv2.

## Configuration Assumptions & Placeholders
- **Carrier Peering IP:** BGP neighbor IP requires ISP coordination (`! TODO: BGP neighbor peering IP unassigned`).
- **Illustrative Router IDs:** 10.255.0.X requires Loopback0 interface allocation.
