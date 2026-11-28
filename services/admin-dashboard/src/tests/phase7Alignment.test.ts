import { describe, it, expect, afterEach } from 'vitest';
import { FDC3Resolver, FDC3MappingError, CJCSJob } from '../lib/fdc3/resolver';
import { assertFdc3AppDirectory, getFdc3AppDirectory } from '../lib/fdc3/appd';
import { UsageValidator, UsageEvent } from '../lib/sidl/usageValidation';
import { BitVMBridge, UnavailableBitVMVerifier } from '../lib/support/bitvm';
import { Bip322Bridge } from '../lib/support/bip322';
import { makeFloorRequest, makeVerifierRequest } from './fixtures/verifierFixtures';

describe('Phase 7 Alignment: FDC3 3.0 resolver', () => {
  it('maps a swap pair to fdc3.instrumentList, not a fake single ticker', () => {
    const job: CJCSJob = { id: '1', type: 'DEX_SWAP', instrument: 'BTC/sBTC' };
    const context = FDC3Resolver.mapCJCSToFDC3(job);
    expect(context.type).toBe('fdc3.instrumentList');
    if (context.type !== 'fdc3.instrumentList') throw new Error('wrong context type');
    expect(context.instruments.map((instrument) => instrument.id.ticker)).toEqual(['BTC', 'sBTC']);
  });

  it('maps a single instrument to fdc3.instrument', () => {
    const job: CJCSJob = { id: '1b', type: 'DEX_SWAP', instrument: 'BTC' };
    const context = FDC3Resolver.mapCJCSToFDC3(job);
    expect(context.type).toBe('fdc3.instrument');
    if (context.type !== 'fdc3.instrument') throw new Error('wrong context type');
    expect(context.id.ticker).toBe('BTC');
  });

  it('maps SETTLEMENT to fdc3.payment with ISO 20022 fields', () => {
    const job: CJCSJob = {
      id: '2',
      type: 'SETTLEMENT',
      amount: 150000,
      currency: 'usd',
      uetr: '123e4567-e89b-12d3-a456-426614174000',
      debtor: { name: 'Acme Corp', account: 'GB33BUKB20201555555555' },
      creditor: { name: 'Global Treasury Ltd', account: 'US33CHAS021000021' },
    };
    const context = FDC3Resolver.mapCJCSToFDC3(job);
    expect(context.type).toBe('fdc3.payment');
    if (context.type !== 'fdc3.payment') throw new Error('wrong context type');
    expect(context.id.UETR).toBe('123e4567-e89b-12d3-a456-426614174000');
    expect(context.currency).toBe('USD');
    expect(context.debtor.account).toBe('GB33BUKB20201555555555');
    expect(context.networkRouting?.messageType).toBe('pacs.008');
  });

  it('fails closed when a settlement lacks payment fields', () => {
    const job: CJCSJob = { id: '3', type: 'SETTLEMENT', counterparty: 'ubi:btc:test' };
    expect(() => FDC3Resolver.mapCJCSToFDC3(job)).toThrow(FDC3MappingError);
  });

  it('maps counterparties to fdc3.contact', () => {
    const job: CJCSJob = { id: '4', type: 'COUNTERPARTY', counterparty: 'ubi:btc:test' };
    const context = FDC3Resolver.mapCJCSToFDC3(job);
    expect(context.type).toBe('fdc3.contact');
    if (context.type !== 'fdc3.contact') throw new Error('wrong context type');
    expect(context.id.ubi).toBe('ubi:btc:test');
  });

  it('resolves standard view and payment intents only', () => {
    expect(FDC3Resolver.resolveIntentToUSI('ViewInstrument', { type: 'fdc3.instrument', id: { ticker: 'BTC' } })).toBe('usi:monitor_liquidity');
    expect(FDC3Resolver.resolveIntentToUSI('ViewQuote', { type: 'fdc3.instrument', id: { ticker: 'BTC' } })).toBe('usi:quote');
    expect(FDC3Resolver.resolveIntentToUSI('StartPayment', {
      type: 'fdc3.payment',
      id: { UETR: 'x' },
      amount: 1,
      currency: 'USD',
      debtor: { account: 'a' },
      creditor: { account: 'b' },
    })).toBe('usi:initiate_settlement');
    expect(FDC3Resolver.resolveIntentToUSI('ViewAsset', { type: 'fdc3.instrument', id: { ticker: 'BTC' } })).toBe('usi:unknown_action');
  });

  it('emits a valid FDC3 App Directory record', () => {
    expect(() => assertFdc3AppDirectory()).not.toThrow();
    const directory = getFdc3AppDirectory();
    expect(directory.applications[0]?.appId).toBe('conxian.connector');
    expect(directory.applications[0]?.version).toBe('0.2.0');
    expect(directory.applications[0]?.interop.intents.listensFor.StartPayment?.contexts).toEqual(['fdc3.payment']);
    expect(directory.applications[0]?.interop.intents.listensFor.StartPayment?.resultType).toBe('fdc3.transactionResult');
    expect(directory.applications[0]?.interop.intents.listensFor.GetUser).toBeUndefined();
    for (const intent of ['ViewChart', 'ViewNews', 'ViewResearch', 'ViewContact', 'ViewProfile']) {
      expect(directory.applications[0]?.interop.intents.listensFor[intent]).toBeDefined();
    }
    expect(directory.applications[0]?.interop.intents.raises).toBeUndefined();
    expect(directory.applications[0]?.interop.userChannels).toEqual({
      listensFor: ['fdc3.instrument'],
    });
    expect(directory.applications[0]?.interop.appChannels?.[0]?.listensFor).toEqual([
      'fdc3.instrument',
    ]);
  });
});

describe('Phase 7 Alignment: Usage Validation', () => {
  it('should score strong signals higher than weak signals', () => {
    const strongEvent: UsageEvent = {
      event: 'FIRST_PROOF',
      strength: 'strong',
      identity_hash: 'test',
      metadata: {},
      timestamp: new Date().toISOString()
    };
    const weakEvent: UsageEvent = {
      event: 'DOCS_VIEW',
      strength: 'weak',
      identity_hash: 'test',
      metadata: {},
      timestamp: new Date().toISOString()
    };

    const strongScore = UsageValidator.scoreEvent(strongEvent);
    const weakScore = UsageValidator.scoreEvent(weakEvent);

    expect(strongScore).toBeGreaterThan(weakScore);
    expect(UsageValidator.warrantsTriage(strongScore)).toBe(true);
    expect(UsageValidator.warrantsTriage(weakScore)).toBe(false);
  });
});

describe('Phase 7 Alignment: BitVM2 Floor Manager', () => {
  it('keeps the floor unavailable until a verifier backend is injected', async () => {
    const bridge = new BitVMBridge(new UnavailableBitVMVerifier());
    const result = await bridge.verifyFloor(makeFloorRequest(await makeVerifierRequest()));

    expect(result.verified).toBe(false);
    expect(result.failure_code).toBe('backend_unavailable');
    expect(result.status).toBe('unsupported');
  });

  it('rejects malformed proof bytes before backend dispatch', async () => {
    const verifierRequest = await makeVerifierRequest();
    const bridge = new BitVMBridge(new UnavailableBitVMVerifier());
    const result = await bridge.verifyFloor({
      ...makeFloorRequest(verifierRequest),
      verifier_request: {
        ...verifierRequest,
        proof: { ...verifierRequest.proof, bytes: 'short' },
      },
    });

    expect(result.verified).toBe(false);
    expect(result.failure_code).toBe('malformed_encoding');
  });

  it('rejects challenges without a verified floor', async () => {
    const bridge = new BitVMBridge(new UnavailableBitVMVerifier());
    const challenged = await bridge.challengeTap('proof-789', 42);

    expect(challenged.accepted).toBe(false);
    expect(challenged.failure_code).toBe('invalid_challenge');
  });
});

describe('Phase 7 Alignment: BIP-322 USI Intents', () => {
  afterEach(() => {
    Bip322Bridge.configureVerifier(null);
  });

  it('verifies a USI intent signature only via an injected verifier', async () => {
    const address = 'bc1qtestaddress';
    const intent = { type: 'usi:settlement', amount: 1000 };
    const signature = 'base64signaturelongerthan10';

    const before = await Bip322Bridge.verify(address, JSON.stringify(intent), signature);
    expect(before.valid).toBe(false);

    Bip322Bridge.configureVerifier({ verify: () => true });
    const result = await Bip322Bridge.verify(address, JSON.stringify(intent), signature);
    expect(result.valid).toBe(true);
    expect(result.intent_type).toBe('usi:settlement');
  });

  it('should reject invalid address formats', async () => {
    const result = await Bip322Bridge.verify('invalid', 'msg', 'sig');
    expect(result.valid).toBe(false);
    expect(result.error).toContain('address format');
  });
});

describe('Phase 7 Alignment: BitVM2 Multi-Party Aggregation (G-11)', () => {
  it('does not aggregate signatures without a verified backend result', async () => {
    const bridge = new BitVMBridge(new UnavailableBitVMVerifier());
    const result = await bridge.submitSignature('proof-agg-123', 'verifier-1', 'ab'.repeat(64));

    expect(result.accepted).toBe(false);
    expect(result.failure_code).toBe('aggregation_not_found');
  });

  it('rejects malformed signature encodings', async () => {
    const result = await new BitVMBridge(new UnavailableBitVMVerifier())
      .submitSignature('non-existent', 'v', 's');
    expect(result.accepted).toBe(false);
    expect(result.failure_code).toBe('invalid_signature');
  });
});
