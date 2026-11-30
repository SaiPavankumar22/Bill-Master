/** Isolated regression: an old account response must never reach the next UI. */
import assert from 'node:assert/strict';
import {
  AccountRequestGate, idempotentWrite, isPrivateApiPath, type PendingWrite,
} from '../frontend/src/accountRequests.ts';

let passed = 0;
function check(label: string, condition: boolean): void {
  assert.ok(condition, label);
  passed += 1;
  console.log(`ok    ${label}`);
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

async function flush(): Promise<void> {
  await new Promise(resolve => setImmediate(resolve));
}

check('account deletion uses the private request gate', isPrivateApiPath('/auth/account'));
check('ordinary private data uses the private request gate', isPrivateApiPath('/bootstrap'));
check('signup, login, logout and the session probe stay outside the gate',
  ['/auth/signup', '/auth/login', '/auth/logout', '/auth/me'].every(path => !isPrivateApiPath(path)));

const gate = new AccountRequestGate();
let ui = 'signed out';
let oldSettled = false;
const oldResponse = deferred<string>();
let oldSignal: AbortSignal | undefined;
const oldRequest = gate.run(async ({ signal, checkpoint }) => {
  oldSignal = signal;
  const account = await oldResponse.promise;
  checkpoint();
  ui = account;
  return account;
});
void oldRequest.then(() => { oldSettled = true; }, () => { oldSettled = true; });

gate.reset();
check('an auth transition aborts the old account request', oldSignal?.aborted === true);

const currentResponse = deferred<string>();
const currentRequest = gate.run(async ({ checkpoint }) => {
  const account = await currentResponse.promise;
  checkpoint();
  ui = account;
  return account;
});
currentResponse.resolve('account B');
check('the next account response populates the UI', await currentRequest === 'account B' && ui === 'account B');

oldResponse.resolve('account A secret');
await flush();
check('a late old response cannot overwrite the next account UI', ui === 'account B');
check('a late old response does not settle into caller continuations', !oldSettled);

const lateFailure = deferred<never>();
let staleErrorReachedUi = false;
const failingRequest = gate.run(async ({ checkpoint }) => {
  await lateFailure.promise;
  checkpoint();
});
void failingRequest.catch(() => { staleErrorReachedUi = true; });
gate.reset();
lateFailure.reject(new Error('old account failure'));
await flush();
check('a late old failure cannot populate the next account UI', !staleErrorReachedUi);

const activeError = new Error('current account failure');
await assert.rejects(gate.run(async () => { throw activeError; }), activeError);
check('a current account failure still reaches its caller', true);

const pending: { current: PendingWrite | null } = { current: null };
const firstWrite = idempotentWrite(pending, { amountPaise: 100 });
const firstKey = (firstWrite.headers as Record<string, string>)['Idempotency-Key'];
const retryWrite = idempotentWrite(pending, { amountPaise: 100 });
check('an intentional retry reuses the same reviewed write key',
  firstKey.length === 36
  && (retryWrite.headers as Record<string, string>)['Idempotency-Key'] === firstKey
  && retryWrite.body === firstWrite.body);
const changedWrite = idempotentWrite(pending, { amountPaise: 101 });
check('editing the reviewed payload rotates its idempotency key',
  (changedWrite.headers as Record<string, string>)['Idempotency-Key'] !== firstKey);
pending.current = null;
const freshWrite = idempotentWrite(pending, { amountPaise: 100 });
check('a completed or account-cleared write receives a fresh key',
  (freshWrite.headers as Record<string, string>)['Idempotency-Key'] !== firstKey);

console.log(`\nAll ${passed} account-request isolation checks passed`);
