import { describe, it, expect } from 'vitest';
import { renderToString } from 'react-dom/server';
import { ConfigPage } from './ConfigPage';

describe('ConfigPage Component', () => {
  it('renders initial form controls and header properly', () => {
    const html = renderToString(<ConfigPage />);

    expect(html).toContain('Cisco IOS Configuration Generator');
    expect(html).toContain('Campus LAN (Multilayer Core)');
    expect(html).toContain('Metro MAN (Dual-Homed Ring)');
    expect(html).toContain('Global WAN (OSPF ABR + eBGP)');
    expect(html).toContain('Generate Device Configurations');
    expect(html).toContain('Synthesis Rules &amp; Standards');
  });

  it('renders preset options and input field labels', () => {
    const html = renderToString(<ConfigPage />);

    expect(html).toContain('Network Title');
    expect(html).toContain('Architecture Archetype');
    expect(html).toContain('OSPF Process ID');
    expect(html).toContain('Domain Name (SSH)');
    expect(html).toContain('Enable IEEE 802.1w Rapid-PVST+');
    expect(html).toContain('Generate Management VTY ACL');
  });

  it('renders initial default input values correctly', () => {
    const html = renderToString(<ConfigPage />);

    expect(html).toContain('Campus Enterprise Core');
    expect(html).toContain('netarchitect.internal');
  });
});
