import { describe, it, expect, vi, afterEach } from 'vitest';
import * as nostr from 'nostr-tools';
import { NWCTransport } from '../lib/support/nwc';

describe('NWCTransport (real nostr-tools, relay publish isolated)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('parses a real connection string and builds a real NIP-47 kind-23194 event', async () => {
    const secret = nostr.generateSecretKey();
    const walletPubkey = nostr.getPublicKey(secret);
    const connectionString =
      `nostr+walletconnect://${walletPubkey}?relay=${encodeURIComponent('wss://relay.example')}` +
      `&secret=${Buffer.from(secret).toString('hex')}`;

    // Only the relay publish is external I/O; parsing and event construction are real.
    // publish() resolves one promise per relay, so the return value is Promise<string>[].
    const publishSpy = vi
      .spyOn(nostr.SimplePool.prototype, 'publish')
      .mockReturnValue([Promise.resolve('')]);

    const transport = new NWCTransport();
    const eventId = await transport.payInvoice(connectionString, 'lnbc100n1exampleinvoice');
    transport.close();

    expect(eventId).toMatch(/^[0-9a-f]{64}$/);
    expect(publishSpy).toHaveBeenCalledOnce();

    const [relays, event] = publishSpy.mock.calls[0];
    expect(relays[0]).toBe('wss://relay.example');
    expect(event.kind).toBe(23194);
    expect(event.id).toBe(eventId);
  });
});
