/** Decides what a final speech transcript means while a bill is under review.
 *
 * Keeping this pure makes the safety rule testable: once a review is on screen,
 * only explicit confirm/edit words may act on it, and any other utterance must
 * never reach the parser and replace the draft being reviewed.
 */

export type FinalTranscriptRoute =
  | { kind: 'parse'; text: string }
  | { kind: 'confirm' }
  | { kind: 'edit' }
  | { kind: 'voiceEdit'; text: string }
  | { kind: 'ignore' };

const CONFIRM = /^(సరే|సరి|అవును|ఓకే|ఓకె|నిర్ధారించు|నిర్ధారించండి|నిర్ధారణ|confirm|confirmed|ok|okay|yes)$/i;
const EDIT = /^(మార్చు|మార్చండి|మార్చాలి|ఎడిట్|edit|change)$/i;
const EDIT_PREFIX = /^(?:మార్చు|మార్చండి|ఎడిట్|edit|change)\s+(\S.*)$/i;

function cleanFinalTranscript(text: string): string {
  return text
    .replace(/[.,!?;:"“”'’\s]+$/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export interface RouteOptions {
  /** True when a parsed review card is open for this bill/payment/purchase/stock recount. */
  reviewOpen: boolean;
  /** True after the shopkeeper said "మార్చు" and is now dictating the change. */
  editPending?: boolean;
}

export function routeFinalTranscript(text: string, options: RouteOptions): FinalTranscriptRoute {
  const cleaned = cleanFinalTranscript(text);
  const spoken = text.trim();

  if (!options.reviewOpen) return { kind: 'parse', text: spoken };
  if (!cleaned) return { kind: 'ignore' };

  if (CONFIRM.test(cleaned)) return { kind: 'confirm' };
  if (EDIT.test(cleaned)) return { kind: 'edit' };

  const prefixed = cleaned.match(EDIT_PREFIX);
  if (prefixed) return { kind: 'voiceEdit', text: prefixed[1].trim() };

  if (options.editPending) return { kind: 'voiceEdit', text: cleaned };

  return { kind: 'ignore' };
}
