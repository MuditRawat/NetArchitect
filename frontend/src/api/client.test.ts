import { describe, it, expect, vi } from 'vitest';
import { API_BASE_URL, fetchHealth } from './client';

describe('API Client', () => {
  it('has a default API base URL', () => {
    expect(API_BASE_URL).toBeDefined();
    expect(API_BASE_URL).toContain('http');
  });

  it('fetchHealth successfully parses JSON when status is 200', async () => {
    const mockPayload = {
      status: 'healthy',
      service: 'NetArchitect Backend',
      version: '0.1.0',
    };

    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => mockPayload,
    });

    globalThis.fetch = mockFetch;

    const result = await fetchHealth('http://localhost:8000');
    expect(result).toEqual(mockPayload);
    expect(mockFetch).toHaveBeenCalledWith('http://localhost:8000/api/health', {
      headers: {
        Accept: 'application/json',
      },
    });
  });

  it('fetchHealth throws an error on non-200 responses', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 500,
    });

    globalThis.fetch = mockFetch;

    await expect(fetchHealth('http://localhost:8000')).rejects.toThrow(
      'API health check returned HTTP 500'
    );
  });
});
