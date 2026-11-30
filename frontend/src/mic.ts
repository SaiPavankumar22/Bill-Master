/** Decides what a failed speech upload may do next.
 *
 * The rule: a failed `/api/transcribe` call or a 503 only asks the shopkeeper to
 * press the mic again. It must never start the Web Speech recognizer on its own,
 * because that would silently listen to whatever is said next. The most this
 * module can allow is choosing Web Speech for the *next* deliberate press.
 */

export const MIC_RETRY = 'మళ్లీ మైక్ నొక్కి మాట్లాడండి.';

const BROWSER_NEXT = ' — బ్రౌజర్ వాయిస్ వాడతాం.';
const SERVER_UNREACHABLE = 'వాయిస్ సర్వర్\u200cకు కలవలేకపోయాం.';

export interface MicFailurePlan {
  /** The only reaction a failure may have: show/speak a re-press prompt. */
  kind: 'retry-prompt';
  message: string;
  /** True when the next mic press should use Web Speech instead of Sarvam. */
  useBrowserNext: boolean;
}

export function planMicFailure(status: number | 'network', detail?: string): MicFailurePlan {
  if (status === 503) {
    return {
      kind: 'retry-prompt',
      message: `సర్వర్ వాయిస్ సెటప్ లేదు. ${MIC_RETRY}${BROWSER_NEXT}`,
      useBrowserNext: true,
    };
  }
  if (status === 'network') {
    return {
      kind: 'retry-prompt',
      message: `${SERVER_UNREACHABLE} ${MIC_RETRY}${BROWSER_NEXT}`,
      useBrowserNext: true,
    };
  }
  const spoken = (detail || '').trim();
  return {
    kind: 'retry-prompt',
    message: spoken ? `${spoken} ${MIC_RETRY}` : MIC_RETRY,
    useBrowserNext: false,
  };
}
