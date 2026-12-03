// Daf view (Dec 3 2026): the amud laid out in the shape of the Vilna page, Gemara in the middle, Rashi (or the commentary
// printed in its place) on the inner side, Tosafot on the outer side, drawn by the vendored daf-renderer (vendor/daf-renderer.js).
// The page shape is an approximation: line breaks and where each commentary starts and ends will not match the printed page.
// Every word of the Gemara belongs to a step of the breakdown; the current step is lit in its kind colour, and a tap on any word
// opens that step in Sugya Flow. The pure parts (cleaning, alignment, which commentary) are exported and tested in test/site.test.mjs;
// the drawing part runs only in the browser.

export const DAF_MIN_WIDTH = 760; // narrower than this (phones): no entry points, and the route shows a short note instead
export const DAF_MIN_HEIGHT = 600; // and shorter than this (a phone turned sideways is wide but only ~400px tall): the same

const NIK = /[֑-ׇ]/g; // nikud and te'amim
const strip = s => String(s || "").replace(NIK, "");
export const normWord = w => strip(w).replace(/[^א-ת]/g, "");
const flat = a => Array.isArray(a) ? a.flat(Infinity).filter(x => typeof x === "string" && x.trim()) : (typeof a === "string" && a.trim() ? [a] : []);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" })[c]);

// The Gemara's words as they appear on the page: no tags, no vowels, no modern punctuation. ״ is both a quotation mark and the mark
// inside an abbreviation (ר״ל), so it goes only at the edge of a word.
export function dafWords(segs){
  const plain = flat(segs).map(s => strip(String(s).replace(/<[^>]+>/g, " ")).replace(/[.,;:?!"“”„—–/()[\]{}]/g, " ")).join(" ");
  return plain.split(/\s+/).map(w => w.replace(/^[״']+|[״]+$/g, "")).filter(w => normWord(w));
}

// Which step each word belongs to: walk the steps' phrases in order and match the page's words one by one, looking a few words ahead.
// A word that can't be matched joins the step before it. Returns a step index (0-based) per word, or -1 before the first match.
export function alignSteps(words, steps, lookahead = 6){
  const seq = [];
  (steps || []).forEach((s, k) => (s.phrases || []).forEach(p => strip(String(p.aramaic || "").replace(/<[^>]+>/g, " ").replace(/־/g, " ")).split(/\s+/).forEach(w => { const n = normWord(w); if (n) seq.push([n, k]); })));
  const owner = new Array(words.length).fill(-1);
  let i = 0, matched = 0;
  for (let k = 0; k < words.length; k++) {
    const n = normWord(words[k]);
    for (let la = 0; la < lookahead && i + la < seq.length; la++) if (seq[i + la][0] === n) { i += la; owner[k] = seq[i][1]; i++; matched++; break; }
    if (owner[k] < 0 && k > 0) owner[k] = owner[k - 1];
  }
  owner.matched = matched;
  return owner;
}

// The Gemara as HTML: each run of words of one step is a span the page can light and the reader can tap.
export function mainHtml(words, owner, steps, kindOf){
  let out = "", run = [], at = null;
  const close = () => {
    if (!run.length) return;
    const s = at >= 0 && steps[at], k = s ? kindOf(s.hebrewStepName) : "";
    out += s ? `<span class="st t-${k.k}" data-n="${at + 1}" title="Step ${at + 1}: ${esc(k.en)}. Tap to open it in Sugya Flow">${run.map(esc).join(" ")}</span> ` : `<span>${run.map(esc).join(" ")}</span> `;
    run = [];
  };
  words.forEach((w, k) => { if (owner[k] !== at) { close(); at = owner[k]; } run.push(w); });
  close();
  return out.trim();
}

// One commentary's comments as HTML: the opening words (dibbur hamatchil) in bold.
export function commentHtml(list){
  return flat(list).map(c => {
    const t = strip(String(c).replace(/<[^>]+>/g, " ")).replace(/\s+/g, " ").trim();
    let m = t.match(/^(.{1,160}?)\s[–-]\s([\s\S]*)$/);
    if (!m) m = t.match(/^(.{1,80}?)\.\s([\s\S]*)$/); // Rabbeinu Gershom ends the opening words with a full stop
    return m ? `<b class="dh">${esc(m[1])}</b> ${esc(m[2])}` : esc(t);
  }).join(" ");
}

// Which commentary goes where (checked against Sefaria's coverage, Dec 3 2026). Default: Rashi inside, Tosafot outside.
// inner/outer are lists of Sefaria book prefixes ("<Book>_on_<Masechet>"); two in one column are shown one after the other.
const at = (daf, amud) => daf * 2 + (amud === "b" ? 1 : 0);
export function commentaryPlan(m, daf, amud){
  const x = at(daf, amud);
  if (m === "Bava_Batra") { // Rashi to 29a, Rashbam from 29a (both on 29a, Rashi first)
    if (x < at(29, "a")) return { inner: ["Rashi"], outer: ["Tosafot"] };
    if (x === at(29, "a")) return { inner: ["Rashi", "Rashbam"], outer: ["Tosafot"] };
    return { inner: ["Rashbam"], outer: ["Tosafot"] };
  }
  if (m === "Pesachim" && x >= at(99, "b")) return { inner: ["Rashbam"], outer: ["Tosafot"] }; // Arvei Pesachim: Rashbam in the printed Vilna edition
  if (m === "Nedarim") return { inner: ["Rashi"], outer: ["Tosafot", "Ran"] }; // the Ran (Sefaria's Ran_on_Nedarim is on the Gemara's pages) is the main commentary learned on Nedarim; it goes after Tosafot, and alone where Sefaria has no Tosafot (70a-71b, 72b-77b)
  if (m === "Tamid") return { inner: ["Rabbeinu_Gershom"], outer: [] }; // Sefaria has no Rashi or Tosafot on Tamid
  return { inner: ["Rashi"], outer: ["Tosafot"] };
}
export const BOOK_NAME = { Rashi: "Rashi", Tosafot: "Tosafot", Rashbam: "Rashbam", Rabbeinu_Gershom: "Rabbeinu Gershom", Ran: "the Ran" };

// Layout options for a page this many pixels wide: the 600px look, scaled (fonts, lines and gutters grow and shrink together).
export const DAF_W_MIN = 460, DAF_W_MAX = 1000;
export function dafOptions(width){
  const w = Math.round(Math.max(DAF_W_MIN, Math.min(DAF_W_MAX, width))), f = w / 600, px = (v, d = 1) => (Math.round(v * f * 10 ** d) / 10 ** d) + "px";
  return { contentWidth: w + "px", mainWidth: "48%", fontSize: { main: px(15), side: px(10.5) }, lineHeight: { main: px(19, 0), side: px(14, 0) }, padding: { vertical: px(10, 0), horizontal: px(14, 0) } };
}

/* ---------- the browser part ---------- */
let inst = null, instRoot = null;
export function unmountDaf(){ if (inst) { try { inst.destroy(); } catch {} } inst = null; instRoot = null; }
// root: an empty <div>; main, inner, outer: HTML; amud: "a" | "b". Fonts are loaded first, since the layout is measured from them.
let mountSeq = 0; // only the latest of overlapping calls draws (a double-click on the resize bar asks twice at once)
export async function mountDaf(root, { main, inner, outer, amud, wide, width }){
  const my = ++mountSeq;
  const [{ default: dafRenderer }] = await Promise.all([
    import("./vendor/daf-renderer.js?v=1.1.4-gc1"),
    document.fonts ? Promise.all([document.fonts.load("15px 'Frank Ruhl Libre'", "אב"), document.fonts.load("11px 'Noto Rashi Hebrew'", "אב")]).catch(() => {}) : null
  ]);
  if (my !== mountSeq || !root.isConnected) return null;
  unmountDaf(); root.innerHTML = "";
  const opts = width ? dafOptions(width) : wide
    ? { contentWidth: "700px", mainWidth: "48%", fontSize: { main: "17px", side: "12px" }, lineHeight: { main: "22px", side: "16px" }, padding: { vertical: "12px", horizontal: "16px" } }
    : { contentWidth: "600px", mainWidth: "48%", fontSize: { main: "15px", side: "10.5px" }, lineHeight: { main: "19px", side: "14px" }, padding: { vertical: "10px", horizontal: "14px" } };
  opts.fontFamily = { main: "Frank Ruhl Libre", inner: "Noto Rashi Hebrew", outer: "Noto Rashi Hebrew" };
  root.style.width = opts.contentWidth;
  inst = dafRenderer(root, opts); instRoot = root;
  inst.render(main, inner, outer, amud);
  return inst;
}
export const dafMounted = () => !!(inst && instRoot && instRoot.isConnected);
