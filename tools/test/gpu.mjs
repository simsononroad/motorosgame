import { chromium } from 'playwright-core';
import os from 'os';
const exe = (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome');
const sets = { gl: ['--use-angle=gl'], glegl: ['--use-angle=gl-egl'], vulkan: ['--use-angle=vulkan', '--enable-features=Vulkan'] };
await Promise.all(Object.entries(sets).map(async ([k, a]) => {
  try {
    const b = await chromium.launch({ executablePath: exe, headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', ...a] });
    const p = await b.newPage();
    const r = await p.evaluate(() => {
      const g = document.createElement('canvas').getContext('webgl2'); if (!g) return 'no webgl2';
      const e = g.getExtension('WEBGL_debug_renderer_info');
      return g.getParameter(e.UNMASKED_RENDERER_WEBGL) + ' | clip_control ' + !!g.getExtension('EXT_clip_control') + ' | timer ' + !!g.getExtension('EXT_disjoint_timer_query_webgl2') + ' | multidraw ' + !!g.getExtension('WEBGL_multi_draw');
    });
    console.log(k, r); await b.close();
  } catch (e) { console.log(k, 'ERR', String(e).slice(0, 150)); }
}));
