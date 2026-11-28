// Render Mermaid sequence diagrams (report/figures/<name>.mmd) to PNG with the
// report's sequence settings (mermaid-sequence.json), in headless Chromium.
// Used for the seq-fail-* figures; seq_logos.py then adds the technology badges.
//
//   node report/figures/render_mmd.cjs <mermaid.min.js> <chrome.exe> <name> [<name> ...]
//
// Needs the npm packages mermaid (11.4.1) and playwright-core, installed outside
// the repository; their paths are passed in or resolved from NODE_PATH.
const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright-core');

(async () => {
  const [mermaidJs, chrome, ...names] = process.argv.slice(2);
  const here = __dirname;
  const seqConfig = JSON.parse(fs.readFileSync(path.join(here, 'mermaid-sequence.json'), 'utf8'));
  const browser = await chromium.launch({ executablePath: chrome, headless: true });
  const page = await browser.newPage({ deviceScaleFactor: 2, viewport: { width: 1400, height: 1000 } });
  await page.setContent('<!doctype html><html><body style="margin:0;background:#fff"><div id="d"></div></body></html>');
  await page.addScriptTag({ path: mermaidJs });
  // The split parts of the long sequence diagrams (<name>-<n>.mmd) use the denser settings in
  // mermaid-sequence-split.json so that their text stays legible at print size.
  const splitPath = path.join(here, 'mermaid-sequence-split.json');
  const splitConfig = fs.existsSync(splitPath) ? JSON.parse(fs.readFileSync(splitPath, 'utf8')) : seqConfig;
  for (const name of names) {
    const src = fs.readFileSync(path.join(here, name + '.mmd'), 'utf8');
    // The ERDs (erd-*.mmd) use the larger font in mermaid-erd.json; stack_wide.py then re-packs them.
    const erdPath = path.join(here, 'mermaid-erd.json');
    // The class diagrams use the larger font and tighter spacing in mermaid-class.json.
    const classPath = path.join(here, 'mermaid-class.json');
    const cfg = (name.startsWith('class-') && fs.existsSync(classPath)) ? JSON.parse(fs.readFileSync(classPath, 'utf8'))
      : /-\d+$/.test(name) ? splitConfig
      : (name.startsWith('erd-') && fs.existsSync(erdPath)) ? JSON.parse(fs.readFileSync(erdPath, 'utf8'))
      : seqConfig;
    // The processing diagram keeps its source identical to docs/sequence-diagrams.md; it is drawn with wider
    // participant spacing so that no event name wraps mid-word at print size.
    const drawCfg = name === 'seq-planned-processing'
      ? { ...cfg, sequence: { ...cfg.sequence, width: 190 } } : cfg;
    await page.evaluate(async ({ src, cfg }) => {
      window.mermaid.initialize({ startOnLoad: false, theme: 'default', ...cfg });
      const { svg } = await window.mermaid.render('g' + Date.now(), src);
      document.getElementById('d').innerHTML = svg;
    }, { src, cfg: drawCfg });
    const el = await page.$('#d svg');
    await el.screenshot({ path: path.join(here, name + '.png') });
    console.log('rendered', name + '.png');
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
