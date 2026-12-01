/** Saving and sharing generated bill files (invoice image, invoice PDF). */

export function downloadFile(file: File): void {
  const url = URL.createObjectURL(file);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = file.name;
  anchor.rel = 'noopener';
  document.body.append(anchor);
  // Let the browser commit the download before removing the link.
  window.setTimeout(() => {
    anchor.click();
    anchor.remove();
  }, 0);
  // Give the browser time to finish writing the file before releasing the blob URL.
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

/** Native share sheet when it accepts files, otherwise a download for manual attach. */
export async function shareFile(
  file: File,
  title: string,
  text: string,
): Promise<'shared' | 'downloaded' | 'cancelled'> {
  if (navigator.share && navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title, text });
      return 'shared';
    } catch (error) {
      if ((error as DOMException).name === 'AbortError') return 'cancelled';
    }
  }
  downloadFile(file);
  return 'downloaded';
}