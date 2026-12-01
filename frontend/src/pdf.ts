/** Render clean A4 pages to a PDF without losing Telugu text shaping. */
import { downloadFile } from './shareFile';

let renderingPdf = false;

const nextPaint = () => new Promise<void>(resolve => {
  window.requestAnimationFrame(() => window.setTimeout(resolve, 0));
});

async function renderPdf(pages: string[], css: string) {
  if (!pages.length) throw new Error('No report pages to render');
  if (renderingPdf) throw new Error('A PDF is already being prepared. Please wait for it to finish.');
  renderingPdf = true;

  const root = document.createElement('div');
  try {
    const [{ jsPDF }, html2canvasModule] = await Promise.all([
      import('jspdf'),
      import('html2canvas'),
    ]);
    const html2canvas = html2canvasModule.default;
    await document.fonts.ready;

    root.setAttribute('data-bill-master-pdf', '');
    root.style.cssText = 'position:fixed;left:-12000px;top:0;width:794px;background:#fff;z-index:-1;pointer-events:none;';
    root.innerHTML = `<style>${css}</style>${pages.join('')}`;
    document.body.append(root);

    const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4', compress: true });
    const nodes = Array.from(root.querySelectorAll<HTMLElement>('.bm-pdf-page'));
    for (const [index, node] of nodes.entries()) {
      // Let the button state paint and release the previous canvas before the next page.
      await nextPaint();
      const canvas = await html2canvas(node, {
        backgroundColor: '#ffffff',
        scale: 1.5,
        logging: false,
        useCORS: true,
        width: 794,
        height: 1123,
        windowWidth: 794,
        windowHeight: 1123,
        scrollX: 0,
        scrollY: 0,
      });
      if (index > 0) pdf.addPage();
      pdf.addImage(canvas, 'JPEG', 0, 0, 210, 297, undefined, 'FAST');
      node.remove();
      canvas.width = 0;
      canvas.height = 0;
    }
    return pdf;
  } finally {
    root.remove();
    renderingPdf = false;
  }
}

/** Build the PDF as a File so it can be shared to WhatsApp instead of downloaded. */
export async function pdfFileFromPages(pages: string[], filename: string, css: string): Promise<File> {
  const pdf = await renderPdf(pages, css);
  return new File([pdf.output('blob')], filename, { type: 'application/pdf' });
}

export async function downloadPdfPages(pages: string[], filename: string, css: string): Promise<void> {
  downloadFile(await pdfFileFromPages(pages, filename, css));
}