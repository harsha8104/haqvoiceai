export async function api(path, options) {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => null);
  if (!response.ok) throw new Error(typeof payload?.detail === "string" ? payload.detail : "");
  return payload;
}

export const json = (value) => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(value),
});

export async function savePdf(text) {
  await Promise.all([
    document.fonts.load('29px "Noto Sans Telugu"', "తెలుగు"),
    document.fonts.load('29px "Noto Sans Devanagari"', "हिन्दी"),
  ]);
  await document.fonts.ready;
  const { jsPDF } = await import("jspdf");
  const pdf = new jsPDF();
  const canvas = document.createElement("canvas");
  canvas.width = 1240;
  canvas.height = 1754;
  const ctx = canvas.getContext("2d");
  const margin = 110;
  const font = '29px "Noto Sans Telugu", "Noto Sans Devanagari", "Nirmala UI", sans-serif';
  const lines = [];
  const segmenter = new Intl.Segmenter(undefined, { granularity: "grapheme" });
  ctx.font = font;
  for (const paragraph of text.split("\n")) {
    let line = "";
    for (const word of paragraph.trim().split(/\s+/)) {
      const joined = line ? line + " " + word : word;
      if (ctx.measureText(joined).width <= canvas.width - 2 * margin) {
        line = joined;
        continue;
      }
      if (line) lines.push(line);
      line = "";
      for (const { segment } of segmenter.segment(word)) {
        if (ctx.measureText(line + segment).width > canvas.width - 2 * margin) {
          lines.push(line);
          line = "";
        }
        line += segment;
      }
    }
    lines.push(line);
  }
  for (let start = 0; start < lines.length; start += 34) {
    if (start) pdf.addPage();
    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#cc5f22";
    ctx.fillRect(margin, 82, 66, 5);
    ctx.fillStyle = "#152444";
    ctx.font = font;
    lines.slice(start, start + 34).forEach((line, index) => ctx.fillText(line, margin, 144 + index * 44));
    pdf.addImage(canvas.toDataURL("image/jpeg", 0.94), "JPEG", 0, 0, 210, 297);
  }
  pdf.save("HaqVoice-complaint.pdf");
}
