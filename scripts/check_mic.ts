/** Regression check for the speech-upload failure path.
 *
 * Run: node --experimental-strip-types scripts/check_mic.ts
 *
 * The rule under test: a failed Sarvam upload or a 503 may only ask the
 * shopkeeper to press the mic again. It must never start Web Speech listening
 * on its own, so the failure plan is always a prompt and the component code that
 * handles the upload calls no recognizer.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { MIC_RETRY, planMicFailure } from '../frontend/src/mic.ts';

let passed = 0;

function check(label: string, condition: boolean): void {
  assert.ok(condition, label);
  passed += 1;
  console.log(`ok    ${label}`);
}

const unavailable = planMicFailure(503);
check(
  '503 asks to press the mic again',
  unavailable.kind === 'retry-prompt' && unavailable.message.includes(MIC_RETRY),
);
check('503 uses Web Speech only on the next press', unavailable.useBrowserNext === true);
check(
  '503 explains that server voice is not configured',
  unavailable.message.includes('సర్వర్ వాయిస్ సెటప్ లేదు'),
);

const failed = planMicFailure('network');
check(
  'failed upload asks to press the mic again',
  failed.kind === 'retry-prompt' && failed.message.includes(MIC_RETRY),
);
check('failed upload uses Web Speech only on the next press', failed.useBrowserNext === true);

const rejected = planMicFailure(502, 'వాయిస్ గుర్తించలేకపోయాం. మళ్లీ ప్రయత్నించండి.');
check(
  'rejected upload shows the server detail and asks to press again',
  rejected.kind === 'retry-prompt' &&
    rejected.message.startsWith('వాయిస్ గుర్తించలేకపోయాం') &&
    rejected.message.includes(MIC_RETRY),
);
check('rejected upload retries Sarvam, not Web Speech', rejected.useBrowserNext === false);

const rejectedWithoutDetail = planMicFailure(422);
check(
  'rejected upload without a detail still asks to press again',
  rejectedWithoutDetail.message === MIC_RETRY && rejectedWithoutDetail.useBrowserNext === false,
);

const plans: [string, ReturnType<typeof planMicFailure>][] = [
  ['503', unavailable],
  ['network', failed],
  ['rejected', rejected],
  ['rejected-without-detail', rejectedWithoutDetail],
];
for (const [name, plan] of plans) {
  check(
    `${name} plan carries only a prompt and a next-press choice`,
    Object.keys(plan).sort().join(',') === 'kind,message,useBrowserNext' && plan.kind === 'retry-prompt',
  );
}

const source = readFileSync(new URL('../frontend/src/main.tsx', import.meta.url), 'utf8');
const start = source.indexOf('const sendAudio=');
const end = source.indexOf('const recordForServer=', start);
check('the upload handler is present and readable', start >= 0 && end > start);

const handler = start >= 0 && end > start ? source.slice(start, end) : '';
check('the upload handler routes every failure through planMicFailure', handler.includes('planMicFailure'));
check(
  'the upload handler never calls the mic or Web Speech',
  !/recognize\s*\(/.test(handler) && !/startMic\s*\(/.test(handler) && !/SpeechRecognition/.test(handler),
);
check('the upload handler starts no recognizer', !/\.start\s*\(/.test(handler));

console.log(`\nAll ${passed} mic-failure checks passed`);
