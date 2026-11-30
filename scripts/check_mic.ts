/** Regression check for the speech-upload and microphone-permission failures.
 *
 * Run: node --experimental-strip-types scripts/check_mic.ts
 *
 * The rule under test: a failed Sarvam upload, a 503, or a denied microphone
 * permission may only ask the shopkeeper to press the mic again. None of them may
 * start Web Speech listening on its own, so every failure plan is a prompt and
 * the component code that handles the failure calls no recognizer.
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

const denied = planMicFailure('permission');
check(
  'denied microphone permission asks to press the mic again',
  denied.kind === 'retry-prompt' &&
    denied.message.includes('మైక్ అనుమతి') &&
    denied.message.includes(MIC_RETRY),
);
check('denied permission leaves Web Speech for a deliberate press', denied.useBrowserNext === false);

check(
  'every failure plan is only a prompt with a next-press choice',
  Object.keys(denied).sort().join(',') === 'kind,message,useBrowserNext' &&
    [unavailable, failed, rejected, rejectedWithoutDetail, denied].every(
      plan => plan.kind === 'retry-prompt',
    ),
);

const source = readFileSync(new URL('../frontend/src/main.tsx', import.meta.url), 'utf8');
check('spoken replies use Sarvam, never browser speech synthesis', !source.includes('speechSynthesis'));
check('the mic uses click-to-toggle without press/release handlers',
  source.includes('onClick={toggleMic}') && !source.includes('onPointerDown={e=>{e.preventDefault();startMic()}}'));
check('daily briefing uses the existing Sarvam playback gate',
  source.includes("api<DailyBriefing>('/briefing/daily')") &&
    source.includes('say(briefing.text)') &&
    source.includes('stopSpeech();if(!voiceEnabled||!boot?.tts||!text.trim())return'));
check('Settings persists the voice switch and stops playback when switched off',
  source.includes('role="switch"') && source.includes('bm-voice-enabled') &&
    source.includes('if(voiceEnabled)stopSpeech();setVoiceEnabled(!voiceEnabled)'));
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

const recStart = source.indexOf('const recordForServer=');
const recEnd = source.indexOf('const startMic=', recStart);
check('the permission handler is present and readable', recStart >= 0 && recEnd > recStart);

const recorder = recStart >= 0 && recEnd > recStart ? source.slice(recStart, recEnd) : '';
check(
  'the microphone-permission failure routes through planMicFailure',
  recorder.includes("planMicFailure('permission')"),
);

const permissionAt = recorder.indexOf("planMicFailure('permission')");
const permissionBranch = permissionAt >= 0 ? recorder.slice(permissionAt) : '';
check(
  'the microphone-permission failure never opens the mic or Web Speech',
  Boolean(permissionBranch) &&
    !/recognize\s*\(/.test(permissionBranch) &&
    !/\.start\s*\(/.test(permissionBranch) &&
    !/SpeechRecognition/.test(permissionBranch),
);

console.log(`\nAll ${passed} mic-failure checks passed`);
