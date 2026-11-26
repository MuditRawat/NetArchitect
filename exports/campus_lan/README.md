# NetArchitect — Campus LAN Configuration Export Set

## Scenario Profile
- **Title:** Campus LAN
- **Category:** Local Area Network
- **Scale:** 3 Buildings, 1600 Endpoints
- **Root Network Plan:** 10.10.0.0/16 (Allocated across 5 subnets)

## Devices Generated (7 total)
- `CORE-SW-01.cfg`: CORE-SW-01 (Role: core_router, Tier: core)
- `DIST-SW-1A.cfg`: DIST-SW-1A (Role: distribution_router, Tier: distribution)
- `ACC-SW-1A.cfg`: ACC-SW-1A (Role: access_switch, Tier: access)
- `DIST-SW-2A.cfg`: DIST-SW-2A (Role: distribution_router, Tier: distribution)
- `ACC-SW-2A.cfg`: ACC-SW-2A (Role: access_switch, Tier: access)
- `DIST-SW-3A.cfg`: DIST-SW-3A (Role: distribution_router, Tier: distribution)
- `ACC-SW-3A.cfg`: ACC-SW-3A (Role: access_switch, Tier: access)

## Key Architectural Decisions
1. **Layer 2 VLAN & Trunking:** IEEE 802.1Q trunks with explicit allowed VLAN lists (`10,20,30,40,50`). DTP disabled with `switchport nonegotiate`.
2. **Spanning Tree:** IEEE 802.1w Rapid-PVST+ enabled globally. Campus Core is root bridge (priority 4096); Distribution switches are secondary roots (priority 8192/16384). Access ports protected with PortFast and BPDU Guard default.
3. **Layer 3 Gateways:** SVI interfaces on Distribution switches terminating default gateways for each VLSM subnet.
4. **Routing:** OSPFv2 (Process 1) in Area 0 backbone.
5. **Security:** SSHv2 on VTY lines 0-15 with local authentication (`login local`) and standard management ACL `VTY_MGMT_ACCESS`.

## Configuration Assumptions & Placeholders
- **Router IDs:** Emitted with illustrative format `10.255.0.X`; physical deployment requires configuring explicit Loopback0 interfaces.
- **Port Ranges:** Access client port range `GigabitEthernet0/10 - 24` is an illustrative template to be mapped to physical switch port density.
- **Credentials:** Administrative secret placeholder `<SPECIFY_SECURE_PASSWORD>` must be replaced and RSA keys generated (`crypto key generate rsa modulus 2048`).
