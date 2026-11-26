# NetArchitect — Network Recommendation and Cisco IOS Configuration Engine

**Course:** CIC-307 Computer Networks  
**Project:** NetArchitect Academic Mini-Project  
**Repository:** `C:\Users\mudit\OneDrive\Desktop\NetArchitect`  
**License:** Educational / Academic Use  

---

## 1. Project Overview & Problem Statement

Designing modern enterprise computer networks requires synthesizing physical transport media, hierarchical topologies, Variable Length Subnet Masking (VLSM), dynamic routing protocols, and vendor-specific configuration syntax into a cohesive, loop-free infrastructure. 

Network engineering students and administrators often struggle with:
1. Selecting physical media (Cat6a copper vs. OM4 multimode vs. OS2 single-mode) consistent with IEEE 802.3 distance and dispersion constraints.
2. Allocating IP subnets without address space exhaustion or subnet fragmentation.
3. Designing deterministic OSPF area boundaries, Area Border Router (ABR) placements, and exterior BGP transit sessions.
4. Manually generating error-prone Cisco IOS configuration CLI stanzas for heterogeneous device roles.

**NetArchitect** solves this by providing a deterministic, rule-based recommendation and synthesis engine. It translates high-level scenario parameters into mathematical VLSM plans, hierarchical topologies, resilient OSPF/BGP routing architectures, and production-grade Cisco IOS configurations—all backed by formal technical justifications and packet-flow explainability.

---

## 2. Technology Stack

- **Backend:**
  - Python 3.14 / 3.10+
  - FastAPI (REST API with strict OpenAPI schema validation)
  - Pydantic v2 (Strict typing, boundary validation, and zero-hallucination data integrity)
  - Pytest (Comprehensive unit, boundary, and pipeline integration test suite)
  - Uvicorn (ASGI HTTP Server)
- **Frontend:**
  - React 19 + TypeScript (Strict compiler flags)
  - Vite 8 (Ultra-fast HMR and production bundle optimization)
  - Tailwind CSS 4 (Engineering dashboard UI)
  - Lucide React (Networking and dashboard iconography)
  - Vitest (Component and API client testing)
- **Network Standards Emulated:**
  - IEEE 802.3an (10GBASE-T Cat6a copper)
  - IEEE 802.3ae (10GBASE-SR OM4 MMF & 10GBASE-LR/ER OS2 SMF)
  - IEEE 802.1Q (VLAN Trunking)
  - IEEE 802.1w (Rapid Per-VLAN Spanning Tree / Rapid-PVST+)
  - RFC 2328 (OSPFv2 Link-State Dynamic Routing)
  - RFC 4271 / RFC 6793 (BGP-4 Exterior Gateway Protocol)
  - RFC 1878 / RFC 4632 (VLSM and CIDR)

---

## 3. Architecture & Major Modules

NetArchitect is partitioned into modular, decoupled recommendation engines:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        NetArchitect Frontend                          │
│   (Scenario Planner │ Topology │ Routing │ VLSM │ Device Configs)      │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ HTTP / JSON
┌────────────────────────────────────▼───────────────────────────────────┐
│                     FastAPI Application Gateway                        │
│             /api/scenarios  /api/media  /api/vlsm                      │
│             /api/routing    /api/topology  /api/config                 │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │
         ┌───────────────────────────┼───────────────────────────┐
         ▼                           ▼                           ▼
┌──────────────────┐        ┌──────────────────┐        ┌──────────────────┐
│ Scenario Catalog │        │  Physical Media  │        │   VLSM Subnet    │
│   & Validator    │        │  Decision Engine │        │ Allocation Engine│
└──────────────────┘        └──────────────────┘        └──────────────────┘
         │                           │                           │
         ▼                           ▼                           ▼
┌──────────────────┐        ┌──────────────────┐        ┌──────────────────┐
│ Routing Protocol │        │ Network Topology │        │  Cisco IOS CLI   │
│ Decision Engine  │        │ Synthesis Engine │        │ Synthesis Engine │
└──────────────────┘        └──────────────────┘        └──────────────────┘
```

1. **Scenario Catalog & Validator (`app/services/scenario_validator.py`):**  
   Validates network scale, site count, endpoint density, and link bounds against strict schemas. Rejects contradictory or boolean-polluted inputs.
2. **Physical Media Decision Engine (`app/engines/media_engine.py`):**  
   Determines optimal physical links based on measured distance:
   - $\le 100\text{ m}$: Cat6a copper (10GBASE-T)
   - $100\text{ m} < d \le 400\text{ m}$: OM4 multimode fiber (10GBASE-SR, 850 nm)
   - $400\text{ m} < d \le 10\text{ km}$: OS2 single-mode fiber (10GBASE-LR, 1310 nm)
   - $10\text{ km} < d \le 40\text{ km}$: OS2 single-mode fiber (10GBASE-ER, 1550 nm)
   - $> 40\text{ km}$: Explicitly flagged as unsupported by standard 10G optics (requires carrier DWDM/OTN).
3. **VLSM Subnet Allocator (`app/engines/vlsm_engine.py`):**  
   Implements a deterministic, largest-first allocation algorithm with binary prefix sizing. Calculates network ID, usable host range, broadcast address, subnet mask, wildcard mask, and gateway IP without address overlaps or fragmentation.
4. **Routing Architecture Engine (`app/engines/routing_engine.py`):**  
   Recommends routing protocol (Single-Area OSPF, Multi-Area OSPF, or Hybrid OSPF+eBGP). Synthesizes Area 0 backbone, regional areas, ABR router placement, and BGP redistribution policies.
5. **Topology Synthesis Engine (`app/engines/topology_engine.py`):**  
   Builds hierarchical (Core-Distribution-Access), Hub-and-Spoke, or Partial-Mesh topologies with graph-theoretic validation (cycle detection, bridge link identification, and SPOF detection).
6. **Cisco IOS Configuration Generator (`app/engines/config_engine.py`):**  
   Synthesizes deployment-ready Cisco IOS CLI stanzas for each device in the network:
   - Layer 2/3 isolation (VLAN databases and Spanning Tree restricted to switches; omitted on pure routers).
   - 802.1Q trunking with explicit allowed VLAN lists.
   - SVI default gateways matching VLSM allocations.
   - OSPFv2 processes and area bindings.
   - BGP-4 exterior transit with explicit TODO placeholders for unassigned carrier IPs.
   - SSHv2 and local authentication hardening on VTY lines 0–15.

---

## 4. Preset Scenarios

NetArchitect includes three reference architecture presets:

1. **Campus LAN:**
   - Academic / corporate multi-building campus (3 buildings, 1,600 endpoints).
   - Multilayer Core and Distribution switches, Layer 2 Access switches.
   - Cat6a horizontal runs, OM4 inter-building uplinks, Rapid-PVST+, Single/Multi-Area OSPF.
2. **Metro MAN:**
   - Financial services colocation connecting Corporate HQ with 2 remote data centers (15–35 km reach).
   - OS2 single-mode fiber (10GBASE-ER), dual-homed resilient star topology, low-latency OSPF.
3. **Global WAN:**
   - International enterprise connecting 4 global cities and an AWS Cloud VPC (2,000 distributed endpoints).
   - Pure Layer 3 WAN Hub and Spoke routers, Multi-Area OSPF hierarchy, eBGP external transit peering, IPsec overlays.

---

## 5. Installation and Execution

### Prerequisites
- **Python:** 3.10+ (Tested on Python 3.14.7)
- **Node.js:** 20+ (Tested on Node.js v24.18.0 / npm 11.16.0)

### 1. Backend Setup
```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start backend server
uvicorn app.main:app --reload --port 8000
```
- **Backend API URL:** `http://localhost:8000`
- **Interactive Swagger Documentation:** `http://localhost:8000/docs`
- **ReDoc API Documentation:** `http://localhost:8000/redoc`

### 2. Frontend Setup
```bash
cd frontend

# Install dependencies
npm install

# Start Vite development server
npm run dev
# (On Windows PowerShell if policy restricts scripts: npm.cmd run dev)
```
- **Frontend Application URL:** `http://localhost:5173`

---

## 6. Automated Verification & Test Execution

Run the complete backend regression suite and frontend verification:

```bash
# Backend Pytest Suite (176 tests)
cd backend
.venv\Scripts\pytest -v

# Frontend Vitest Suite (58 tests)
cd frontend
npm.cmd test -- --run

# Frontend TypeScript Typecheck
npx.cmd tsc -b

# Frontend Production Build
npm.cmd run build
```

**Verification Results:**
- **Backend Tests:** **176 passed** (0 failed, 0 skipped across 8 test suites).
- **Frontend Tests:** **58 passed** (0 failed across 5 test suites).
- **TypeScript Typecheck:** **0 errors**.
- **Production Build:** Succeeded cleanly (artifacts generated in `frontend/dist/`).

---

## 7. Submission Artifacts & Exports

- **Configuration Exports:**
  - `exports/campus_lan/`: 7 device `.cfg` files, combined config, and README.
  - `exports/metro_man/`: 3 device `.cfg` files, combined config, and README.
  - `exports/global_wan/`: 5 device `.cfg` files, combined config, and README.
- **AI Audit Log & Packet Flow:**
  - Located in root at [`ai_audit_log.md`](file:///c:/Users/mudit/OneDrive/Desktop/NetArchitect/ai_audit_log.md).
  - Documents 4 genuine AI-generated networking mistakes discovered during development and an end-to-end packet-flow trace (Host-A to Server-B).
- **Simulator Validation Guide:**
  - Located at [`docs/simulator_validation_guide.md`](file:///c:/Users/mudit/OneDrive/Desktop/NetArchitect/docs/simulator_validation_guide.md).
  - Details hardware model mapping and validation steps for Cisco Packet Tracer 9.0.1 (installed at `C:\Program Files\Cisco Packet Tracer 9.0.1\bin\PacketTracer.exe`).
- **Submission Checklist:**
  - Located at [`SUBMISSION_CHECKLIST.md`](file:///c:/Users/mudit/OneDrive/Desktop/NetArchitect/SUBMISSION_CHECKLIST.md).

---

## 8. Known Limitations & College Mini-Project Scope

1. **Hardware Interface Inventories:** Generated interface identifiers (`GigabitEthernet0/X`, `1/0/X`) are illustrative templates derived from logical topology connections. Deploying to physical chassis requires mapping to the target switch/router port slots.
2. **External BGP Carrier IPs:** Carrier peering IPs require ISP coordination. NetArchitect generates explicit `! TODO:` comments rather than fabricating test IP addresses.
3. **Administrative Passwords:** Generates administrative user templates (`username admin privilege 15 secret <SPECIFY_SECURE_PASSWORD>`) with instructions to generate RSA host keys; production credentials are never hardcoded.
