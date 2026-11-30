/** Abort and invalidate private requests whenever the signed-in account changes. */
type AccountRequestContext = {
  signal: AbortSignal;
  checkpoint: () => void;
};

const STALE = Symbol('stale-account-request');

export const isPrivateApiPath = (path: string): boolean =>
  !path.startsWith('/auth/') || path === '/auth/account';

export class AccountRequestGate {
  private version = 0;
  private controllers = new Set<AbortController>();

  reset(): void {
    this.version += 1;
    for (const controller of this.controllers) controller.abort();
    this.controllers.clear();
  }

  async run<T>(work: (context: AccountRequestContext) => Promise<T>): Promise<T> {
    const version = this.version;
    const controller = new AbortController();
    this.controllers.add(controller);
    const checkpoint = () => {
      if (version !== this.version) throw STALE;
    };

    try {
      const result = await work({ signal: controller.signal, checkpoint });
      checkpoint();
      return result;
    } catch (error) {
      if (version === this.version) throw error;
      // Do not run an old caller's then/catch/finally continuations in the next
      // account. Auth transitions clear busy/listening UI state separately.
      return new Promise<T>(() => {});
    } finally {
      this.controllers.delete(controller);
    }
  }
}

export type PendingWrite = { fingerprint: string; key: string };

/** Reuse a key for the same reviewed write; rotate it when the payload changes. */
export const idempotentWrite = (
  ref: { current: PendingWrite | null },
  body: unknown,
): RequestInit => {
  const fingerprint = JSON.stringify(body);
  if (ref.current?.fingerprint !== fingerprint) {
    ref.current = { fingerprint, key: crypto.randomUUID() };
  }
  return {
    method: 'POST',
    headers: { 'Idempotency-Key': ref.current.key },
    body: fingerprint,
  };
};

export const accountRequests = new AccountRequestGate();
