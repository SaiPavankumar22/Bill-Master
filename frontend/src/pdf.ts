/** Render clean A4 report pages to a downloadable PDF without losing Telugu text shaping. */
export async function downloadPdfPages(pages: string[], filename: string, css: string): Promise<void> {
  if (!pages.length) throw new Error('No report pages to render');
  const [{ jsPDF }, html2canvasModule] = await Promise.all([
    import('jspdf'),
    import('html2canvas'),
  ]);
  const html2canvas = html2canvasModule.default;
  await document.fonts.ready;

  const root = document.createElement('div');
  root.setAttribute('data-bill-master-pdf', '');
  root.style.cssText = 'position:fixed;left:-12000px;top:0;width:794px;background:#fff;z-index:-1;';
  root.innerHTML = `<style>${css}</style>${pages.join('')}`;
  document.body.append(root);

  try {
    const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4', compress: true });
    const nodes = Array.from(root.querySelectorAll<HTMLElement>('.bm-pdf-page'));
    for (const [index, node] of nodes.entries()) {
      const canvas = await html2canvas(node, {
        backgroundColor: '#ffffff',
        scale: 1.75,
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
      pdf.addImage(canvas.toDataURL('image/jpeg', 0.94), 'JPEG', 0, 0, 210, 297, undefined, 'FAST');
      node.remove();
    }
    pdf.save(filename);
  } finally {
    root.remove();
  }
}
