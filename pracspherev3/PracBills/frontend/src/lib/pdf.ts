/** Save a rendered bill as a PDF file (A4 portrait), without the browser's print dialog.
 *  The libraries are loaded on first use so they stay out of the main bundle. */
export async function saveElementAsPdf(el: HTMLElement, filename: string): Promise<void> {
  const [{ default: html2canvas }, { jsPDF }] = await Promise.all([import("html2canvas-pro"), import("jspdf")]);
  // the sheet's own background (--pr-surface); JPEG has no transparency, so never leave it unset
  const canvas = await html2canvas(el, { scale: 2, backgroundColor: getComputedStyle(el).backgroundColor, useCORS: true, logging: false });
  const pdf = new jsPDF({ unit: "mm", format: "a4", orientation: "portrait", compress: true });
  const margin = 10;
  const pageW = pdf.internal.pageSize.getWidth() - margin * 2;
  const pageH = pdf.internal.pageSize.getHeight() - margin * 2;
  const pxPerMm = canvas.width / pageW;
  const slicePx = Math.floor(pageH * pxPerMm);
  // Long bills run over several pages: cut the image into page-high slices.
  for (let y = 0, page = 0; y < canvas.height; y += slicePx, page += 1) {
    const h = Math.min(slicePx, canvas.height - y);
    const part = document.createElement("canvas");
    part.width = canvas.width;
    part.height = h;
    const ctx = part.getContext("2d");
    if (!ctx) throw new Error("Canvas is not available in this browser");
    ctx.drawImage(canvas, 0, y, canvas.width, h, 0, 0, canvas.width, h);
    if (page > 0) pdf.addPage();
    pdf.addImage(part.toDataURL("image/jpeg", 0.92), "JPEG", margin, margin, pageW, h / pxPerMm);
  }
  pdf.save(filename);
}

/** "Sale Invoice INV-2.pdf"; characters Windows does not allow in file names become "-". */
export function pdfName(label: string, number: string): string {
  return `${label} ${number}`.replace(/[\\/:*?"<>|]+/g, "-").trim() + ".pdf";
}
