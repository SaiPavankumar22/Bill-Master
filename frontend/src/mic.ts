/** Decides what a failed speech upload or microphone permission may do next.
 *
 * The rule: a failed `/api/transcribe` call, a 503, or a denied microphone
 * permission only asks the shopkeeper to press the mic again. None of them may
 * start the Web Speech recognizer on its own, because that would silently listen
 * to whatever is said next. The most this module can allow is choosing Web
 * Speech for the *next* deliberate press.
 */

export const MIC_RETRY = 'మళ్లీ మైక్ నొక్కి మాట్లాడండి.';

const BROWSER_NEXT = ' — బ్రౌజర్ వాయిస్ వాడతాం.';
const SERVER_UNREACHABLE = 'వాయిస్ సర్వర్\u200cకు కలవలేకపోయాం.';
const MIC_PERMISSION = 'మైక్ అనుమతి ఇవ్వండి.';

export interface MicFailurePlan {
  /** The only reaction a failure may have: show/speak a re-press prompt. */
  kind: 'retry-prompt';
  message: string;
  /** True when the next mic press should use Web Speech instead of Sarvam. */
  useBrowserNext: boolean;
}

export function planMicFailure(
  status: number | 'network' | 'permission',
  detail?: string,
): MicFailurePlan {
  if (status === 'permission') {
    return {
      kind: 'retry-prompt',
      message: `${MIC_PERMISSION} ${MIC_RETRY}`,
      useBrowserNext: false,
    };
  }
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
