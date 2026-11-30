/** Regression check for the review-state voice router.
 *
 * Run: node --experimental-strip-types scripts/check_review.ts
 *
 * The rule under test: once a bill/payment/purchase/stock review is on screen, only
 * explicit confirm/edit words may act on it; any other final transcript must
 * never be handed to the parser where it could replace the reviewed draft.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { routeFinalTranscript } from '../frontend/src/voice.ts';

let passed = 0;

function expect(label: string, actual: unknown, expected: unknown): void {
  assert.deepEqual(actual, expected, label);
  passed += 1;
  console.log(`ok    ${label}`);
}

expect(
  'review closed: a bill sentence goes to the parser',
  routeFinalTranscript('రెండు కిలోల చక్కెర', { reviewOpen: false }),
  { kind: 'parse', text: 'రెండు కిలోల చక్కెర' },
);

expect('review open: సరే confirms', routeFinalTranscript('సరే', { reviewOpen: true }), { kind: 'confirm' });
expect(
  'review open: నిర్ధారించండి with punctuation confirms',
  routeFinalTranscript(' నిర్ధారించండి. ', { reviewOpen: true }),
  { kind: 'confirm' },
);
expect('review open: English OK confirms', routeFinalTranscript('Ok.', { reviewOpen: true }), { kind: 'confirm' });
expect('review open: మార్చు enters edit mode', routeFinalTranscript('మార్చు', { reviewOpen: true }), { kind: 'edit' });
expect(
  'review open: మార్చు + text edits one line',
  routeFinalTranscript('మార్చు రెండు కిలోల చక్కెర', { reviewOpen: true }),
  { kind: 'voiceEdit', text: 'రెండు కిలోల చక్కెర' },
);
expect(
  'edit pending: dictated change becomes a line edit',
  routeFinalTranscript('ఐదు కిలోలు', { reviewOpen: true, editPending: true }),
  { kind: 'voiceEdit', text: 'ఐదు కిలోలు' },
);
expect(
  'review open: a stray new bill is ignored, not parsed',
  routeFinalTranscript('సూరజ్‌కి మూడు కిలోల బియ్యం నగదు', { reviewOpen: true }),
  { kind: 'ignore' },
);
expect('review open: noise is ignored', routeFinalTranscript('ఎం ఏదో', { reviewOpen: true }), { kind: 'ignore' });
expect(
  'stock recount review: a stock query cannot replace the pending recount',
  routeFinalTranscript('చక్కెర స్టాక్ ఎంత ఉంది', { reviewOpen: true }),
  { kind: 'ignore' },
);
expect(
  'review open: a daily briefing request cannot replace the pending review',
  routeFinalTranscript('ఈ రోజు లెక్కలు చెప్పు', { reviewOpen: true }),
  { kind: 'ignore' },
);
expect('review open: empty transcript is ignored', routeFinalTranscript('   ', { reviewOpen: true }), { kind: 'ignore' });

const source = readFileSync(new URL('../frontend/src/main.tsx', import.meta.url), 'utf8');
const loaderStart = source.indexOf('const showDailyBriefing=');
const loaderEnd = source.indexOf('const brief=', loaderStart);
const briefingLoader = loaderStart >= 0 && loaderEnd > loaderStart ? source.slice(loaderStart, loaderEnd) : '';
expect(
  'the visible briefing button cannot clear a pending review',
  briefingLoader.includes('setMessage(briefing.text)') &&
    briefingLoader.includes('say(briefing.text)') &&
    !briefingLoader.includes('setParsed'),
  true,
);

console.log(`\nAll ${passed} review voice-command checks passed`);
