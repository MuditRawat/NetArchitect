import { describe, it, expect } from 'vitest';
import { renderToString } from 'react-dom/server';
import {
  SubnettingPage,
  validateSubnetInputs,
  subnettingReducer,
  createInitialSubnettingState,
  DEFAULT_ROOT_NETWORK,
  DEFAULT_ROWS,
  type SubnetRowInput,
} from './SubnettingPage';
import type {
  VLSMAllocationResult,
  AddressExhaustionDetail,
} from '../../api/client';

const mockSuccessfulAllocation: VLSMAllocationResult = {
  root_network: '192.168.10.0/24',
  root_netmask: '255.255.255.0',
  root_prefix_length: 24,
  total_root_addresses: 256,
  total_hosts_requested: 89,
  total_usable_allocated: 180,
  allocated_address_count: 192,
  unallocated_address_count: 64,
  address_utilization_percentage: 75,
  subnets: [
    {
      name: 'Engineering',
      required_hosts: 50,
      allocated_hosts: 62,
      total_addresses: 64,
      prefix_length: 26,
      subnet_mask: '255.255.255.192',
      wildcard_mask: '0.0.0.63',
      network_address: '192.168.10.0',
      broadcast_address: '192.168.10.63',
      first_usable_ip: '192.168.10.1',
      last_usable_ip: '192.168.10.62',
      usable_range: '192.168.10.1 - 192.168.10.62',
      gateway_ip: '192.168.10.1',
      efficiency_percentage: 80.65,
      rationale: 'Subnet requirement of 50 hosts fits in /26 (62 usable).',
    },
    {
      name: 'Sales-Dept',
      required_hosts: 25,
      allocated_hosts: 30,
      total_addresses: 32,
      prefix_length: 27,
      subnet_mask: '255.255.255.224',
      wildcard_mask: '0.0.0.31',
      network_address: '192.168.10.64',
      broadcast_address: '192.168.10.95',
      first_usable_ip: '192.168.10.65',
      last_usable_ip: '192.168.10.94',
      usable_range: '192.168.10.65 - 192.168.10.94',
      gateway_ip: null, // Test case: null gateway IP
      efficiency_percentage: 83.33,
      rationale: 'Subnet requirement of 25 hosts fits in /27 (30 usable).',
    },
  ],
  unallocated_blocks: ['192.168.10.192/26'],
  allocation_rationale: 'Successfully allocated 2 subnets via largest-first descending allocation.',
};

const mockFullUtilizationAllocation: VLSMAllocationResult = {
  ...mockSuccessfulAllocation,
  total_root_addresses: 256,
  allocated_address_count: 256,
  unallocated_address_count: 0,
  address_utilization_percentage: 100,
  unallocated_blocks: [], // Empty unallocated blocks
};

const mockExhaustionDetail: AddressExhaustionDetail = {
  error_type: 'AddressExhaustionError',
  subnet_name: 'Overloaded-VLAN',
  required_hosts: 300,
  required_block_size: 512,
  root_network: '192.168.10.0/24',
  available_capacity: 256,
  message: 'Insufficient address capacity in root network 192.168.10.0/24 to allocate subnet "Overloaded-VLAN" needing 512 addresses (only 256 available).',
};

describe('SubnettingPage & VLSM Frontend Component Suite', () => {
  describe('Initial Render & Structure', () => {
    it('renders the initial page with title, default inputs, and empty state', () => {
      const html = renderToString(<SubnettingPage />);
      expect(html).toContain('IP &amp; Subnet Allocation Engine');
      expect(html).toContain('VLSM Engine');
      expect(html).toContain(DEFAULT_ROOT_NETWORK);
      expect(html).toContain('Engineering');
      expect(html).toContain('Sales-Dept');
      expect(html).toContain('IoT-Devices');
      expect(html).toContain('PointToPoint');
      expect(html).toContain('First Usable (.1)');
      expect(html).toContain('Last Usable');
      expect(html).toContain('No Gateway');
      expect(html).toContain('Awaiting Allocation Parameters');
      expect(html).toContain('Allocate Subnets');
    });
  });

  describe('Subnet Input Validation Logic (validateSubnetInputs)', () => {
    it('accepts valid default inputs', () => {
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, DEFAULT_ROWS);
      expect(result.isValid).toBe(true);
      expect(result.error).toBeNull();
    });

    it('rejects empty root network CIDR', () => {
      const result = validateSubnetInputs('   ', DEFAULT_ROWS);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('Root IPv4 network CIDR cannot be empty');
    });

    it('rejects empty subnet list', () => {
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, []);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('specify at least one subnet requirement');
    });

    it('rejects blank or whitespace-only subnet names', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: '   ', required_hosts: '20', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('Subnet name cannot be blank');
    });

    it('rejects case-insensitive duplicate subnet names', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: 'DMZ-VLAN', required_hosts: '10', description: '' },
        { id: '2', name: 'dmz-vlan', required_hosts: '20', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('Duplicate subnet name detected');
    });

    it('rejects empty host count', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: '   ', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('Required hosts cannot be empty');
    });

    it('rejects fractional and decimal host counts (e.g. 10.5)', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: '10.5', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('strictly positive whole integer');
    });

    it('rejects text and non-numeric host counts (e.g. "fifty")', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: 'fifty', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('strictly positive whole integer');
    });

    it('rejects zero and negative host counts', () => {
      const rowsZero: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: '0', description: '' },
      ];
      const resZero = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rowsZero);
      expect(resZero.isValid).toBe(false);
      expect(resZero.error).toContain('Required hosts must be at least 1');

      const rowsNeg: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: '-10', description: '' },
      ];
      const resNeg = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rowsNeg);
      expect(resNeg.isValid).toBe(false);
    });

    it('rejects host counts exceeding IPv4 maximum capacity (4,294,967,294)', () => {
      const rows: SubnetRowInput[] = [
        { id: '1', name: 'Dev', required_hosts: '5000000000', description: '' },
      ];
      const result = validateSubnetInputs(DEFAULT_ROOT_NETWORK, rows);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('exceeds IPv4 capacity limits');
    });
  });

  describe('Component-Level Rendering Tests (Mock Responses)', () => {
    // Audit Requirement 1: Successful allocation displays actual summary metric values
    it('displays actual summary metric values upon successful allocation', () => {
      const html = renderToString(
        <SubnettingPage initialAllocationResult={mockSuccessfulAllocation} />
      );

      // Title & Root indicator
      expect(html).toContain('Allocation Results &amp; Address Partitioning');
      expect(html).toContain('Root: 192.168.10.0/24');
      expect(html).toContain('255.255.255.0');

      // Metric card values
      expect(html).toContain('256'); // Root Addresses
      expect(html).toContain('/24 boundary');
      expect(html).toContain('192'); // Allocated Addresses
      expect(html).toContain('64');  // Unallocated Free
      expect(html).toContain('75%'); // Space Utilization
      expect(html).toContain('180'); // Usable Capacity
      expect(html).toContain('89');  // Hosts Requested
    });

    // Audit Requirement 2: Subnet rows display prefix, subnet mask, wildcard mask, network address, broadcast address, and usable IP range
    it('displays prefix, subnet mask, wildcard mask, network address, broadcast address, and usable IP range for allocated subnets', () => {
      const html = renderToString(
        <SubnettingPage initialAllocationResult={mockSuccessfulAllocation} />
      );

      // Subnet 1: Engineering
      expect(html).toContain('Engineering');
      expect(html).toContain('/26');
      expect(html).toContain('255.255.255.192');
      expect(html).toContain('WC: 0.0.0.63');
      expect(html).toContain('192.168.10.0');
      expect(html).toContain('192.168.10.63');
      expect(html).toContain('192.168.10.1 - 192.168.10.62');
      expect(html).toContain('192.168.10.1'); // Gateway IP

      // Subnet 2: Sales-Dept
      expect(html).toContain('Sales-Dept');
      expect(html).toContain('/27');
      expect(html).toContain('255.255.255.224');
      expect(html).toContain('WC: 0.0.0.31');
      expect(html).toContain('192.168.10.64');
      expect(html).toContain('192.168.10.95');
      expect(html).toContain('192.168.10.65 - 192.168.10.94');
    });

    // Audit Requirement 3: A null gateway_ip displays the existing "None" representation
    it('displays the existing "None" representation when gateway_ip is null', () => {
      const html = renderToString(
        <SubnettingPage initialAllocationResult={mockSuccessfulAllocation} />
      );

      // Subnet 2 has gateway_ip: null
      expect(html).toContain('<span class="text-slate-400 italic font-sans text-xs">None</span>');
    });

    // Audit Requirement 4: An empty unallocated_blocks array displays the full-utilization state correctly
    it('displays the 100% capacity full-utilization message when unallocated_blocks is empty', () => {
      const html = renderToString(
        <SubnettingPage initialAllocationResult={mockFullUtilizationAllocation} />
      );

      expect(html).toContain('0 free blocks remaining. Root network address capacity is 100% utilized.');
      expect(html).toContain('100%');
    });

    // Audit Requirement 5: An HTTP 400 exhaustion response displays the relevant diagnostic information
    it('displays the relevant diagnostic information when an HTTP 400 exhaustion error occurs', () => {
      const html = renderToString(
        <SubnettingPage initialExhaustionError={mockExhaustionDetail} />
      );

      expect(html).toContain('Address Exhaustion Error (HTTP 400)');
      expect(html).toContain('Overloaded-VLAN');
      expect(html).toContain('300 hosts');
      expect(html).toContain('512 addresses');
      expect(html).toContain('256 addresses');
      expect(html).toContain(mockExhaustionDetail.message.replace(/"/g, '&quot;'));

      // Ensures the results table is NOT displayed when exhaustion error is active
      expect(html).not.toContain('Allocation Results &amp; Address Partitioning');
    });
  });

  describe('Stale Allocation Result Clearing & State Transitions', () => {
    // Audit Requirement 6: A previous successful result is removed when inputs change
    it('clears previous allocation result when the root network changes', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };
      expect(stateWithResult.allocationResult).not.toBeNull();

      const nextState = subnettingReducer(stateWithResult, {
        type: 'SET_ROOT_NETWORK',
        payload: '10.0.0.0/16',
      });

      expect(nextState.rootNetwork).toBe('10.0.0.0/16');
      expect(nextState.allocationResult).toBeNull();
    });

    it('clears previous allocation result when a subnet name changes', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };

      const nextState = subnettingReducer(stateWithResult, {
        type: 'UPDATE_ROW',
        payload: { id: '1', field: 'name', value: 'UpdatedEngineering' },
      });

      expect(nextState.rows[0].name).toBe('UpdatedEngineering');
      expect(nextState.allocationResult).toBeNull();
    });

    it('clears previous allocation result when a required host count changes', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };

      const nextState = subnettingReducer(stateWithResult, {
        type: 'UPDATE_ROW',
        payload: { id: '1', field: 'required_hosts', value: '100' },
      });

      expect(nextState.rows[0].required_hosts).toBe('100');
      expect(nextState.allocationResult).toBeNull();
    });

    it('clears previous allocation result when a subnet row is added or removed', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };

      // Add row
      const stateAfterAdd = subnettingReducer(stateWithResult, { type: 'ADD_ROW' });
      expect(stateAfterAdd.rows.length).toBe(stateWithResult.rows.length + 1);
      expect(stateAfterAdd.allocationResult).toBeNull();

      // Remove row
      const stateAfterRemove = subnettingReducer(stateWithResult, {
        type: 'REMOVE_ROW',
        payload: { id: '2' },
      });
      expect(stateAfterRemove.rows.some((r) => r.id === '2')).toBe(false);
      expect(stateAfterRemove.allocationResult).toBeNull();
    });

    it('clears previous allocation result when gateway preference changes', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };

      const nextState = subnettingReducer(stateWithResult, {
        type: 'SET_GATEWAY_PREFERENCE',
        payload: 'none',
      });

      expect(nextState.gatewayPreference).toBe('none');
      expect(nextState.allocationResult).toBeNull();
    });

    // Audit Requirement 7: A previous successful result is removed when a subsequent allocation fails
    it('clears previous results immediately when allocation submission begins', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
      };

      const nextState = subnettingReducer(stateWithResult, { type: 'ALLOCATION_START' });

      expect(nextState.loading).toBe(true);
      expect(nextState.allocationResult).toBeNull();
      expect(nextState.clientError).toBeNull();
      expect(nextState.exhaustionError).toBeNull();
      expect(nextState.apiError).toBeNull();
    });

    it('preserves form inputs and ensures no older allocation table is retained when subsequent allocation fails with exhaustion', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
        rootNetwork: '192.168.10.0/24',
      };

      // First, allocation starts (clears results)
      const loadingState = subnettingReducer(stateWithResult, { type: 'ALLOCATION_START' });
      expect(loadingState.allocationResult).toBeNull();

      // Then exhaustion error arrives
      const errorState = subnettingReducer(loadingState, {
        type: 'ALLOCATION_EXHAUSTION',
        payload: mockExhaustionDetail,
      });

      // Verification: allocation table remains cleared, exhaustion detail is set, inputs preserved
      expect(errorState.loading).toBe(false);
      expect(errorState.allocationResult).toBeNull();
      expect(errorState.exhaustionError).toEqual(mockExhaustionDetail);
      expect(errorState.rootNetwork).toBe('192.168.10.0/24');
      expect(errorState.rows).toHaveLength(4);

      // Verify rendered component reflects error without old allocation table
      const html = renderToString(<SubnettingPage initialExhaustionError={errorState.exhaustionError} />);
      expect(html).toContain('Address Exhaustion Error (HTTP 400)');
      expect(html).not.toContain('Allocation Results &amp; Address Partitioning');
    });

    it('preserves form inputs and ensures no older allocation table is retained when subsequent allocation fails with API error', () => {
      const stateWithResult = {
        ...createInitialSubnettingState(),
        allocationResult: mockSuccessfulAllocation,
        rootNetwork: '192.168.10.0/24',
      };

      const loadingState = subnettingReducer(stateWithResult, { type: 'ALLOCATION_START' });
      const errorState = subnettingReducer(loadingState, {
        type: 'ALLOCATION_FAILURE',
        payload: { message: '500 Internal Server Error' },
      });

      expect(errorState.loading).toBe(false);
      expect(errorState.allocationResult).toBeNull();
      expect(errorState.apiError).toBe('500 Internal Server Error');
      expect(errorState.rootNetwork).toBe('192.168.10.0/24');

      const html = renderToString(<SubnettingPage initialApiError={errorState.apiError} />);
      expect(html).toContain('Backend Allocation Error');
      expect(html).toContain('500 Internal Server Error');
      expect(html).not.toContain('Allocation Results &amp; Address Partitioning');
    });

    it('resets all state, errors, and allocation results back to defaults upon RESET', () => {
      const modifiedState = {
        ...createInitialSubnettingState(),
        rootNetwork: '10.0.0.0/8',
        allocationResult: mockSuccessfulAllocation,
        clientError: 'Some error',
        exhaustionError: mockExhaustionDetail,
      };

      const resetState = subnettingReducer(modifiedState, { type: 'RESET' });

      expect(resetState.rootNetwork).toBe(DEFAULT_ROOT_NETWORK);
      expect(resetState.gatewayPreference).toBe('first_usable');
      expect(resetState.rows).toEqual(DEFAULT_ROWS);
      expect(resetState.allocationResult).toBeNull();
      expect(resetState.clientError).toBeNull();
      expect(resetState.exhaustionError).toBeNull();
      expect(resetState.apiError).toBeNull();
      expect(resetState.loading).toBe(false);
    });
  });
});
