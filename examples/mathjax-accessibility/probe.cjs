const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright-core');

const cases = {
  'svg-on': { explorer: true },
  'svg-off': { explorer: false },
  'svg-declarative-off': { explorer: false, assign: false },
  'svg-off-explicit-speech': { explorer: false, speech: true },
  'chtml-off': { explorer: false, component: 'tex-chtml' },
  'svg-assistive-mml': { explorer: false, speech: false, braille: false, assistive: true, menuSettings: true },
  'uncombined-svg-speech': { uncombined: true },
};

function fixture(test) {
  const options = test.uncombined ? {} : { enableMenu: false, enableExplorer: test.explorer };
  if (test.speech !== undefined) options.enableSpeech = test.speech;
  if (test.braille !== undefined) options.enableBraille = test.braille;
  if (test.assistive) options.enableAssistiveMml = true;
  const loader = { paths: { fonts: '/mathjax4/fonts' } };
  if (test.assistive) loader.load = ['a11y/assistive-mml'];
  if (test.uncombined) loader.load = ['input/tex', 'output/svg', 'a11y/speech'];
  if (test.menuSettings) options.menuOptions = {
    settings: { speech: false, braille: false, enrich: false, assistiveMml: true },
  };
  const setExplorer = test.assign === false || test.uncombined || test.menuSettings ? '' :
    `MathJax.startup.document.options.enableExplorer = ${test.explorer};`;
  return String.raw`<!doctype html><meta charset="utf-8"><title>MathJax AX fixture</title>
    <script>
      window.MathJax = {
        loader: ${JSON.stringify(loader)},
        options: ${JSON.stringify(options)},
        startup: { ready() { MathJax.startup.defaultReady(); ${setExplorer} } }
      };
    </script>
    <script defer src="/mathjax4/${test.uncombined ? 'startup' : test.component || 'tex-svg'}.js"></script>
    <p id="formula">\(x+2\)</p>`;
}

const mounts = [
  ['/mathjax4/fonts/mathjax-newcm-font/', path.resolve(__dirname, 'node_modules/@mathjax/mathjax-newcm-font')],
  ['/mathjax4/', path.resolve(__dirname, 'node_modules/mathjax')],
];
const types = {
  '.js': 'application/javascript', '.json': 'application/json',
  '.woff': 'font/woff', '.woff2': 'font/woff2',
};

async function serve(req, res) {
  const pathname = new URL(req.url, 'http://127.0.0.1').pathname;
  const name = pathname.slice(1);
  if (Object.hasOwn(cases, name)) {
    res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
    res.end(fixture(cases[name]));
    return;
  }
  for (const [prefix, directory] of mounts) {
    if (!pathname.startsWith(prefix)) continue;
    const file = path.resolve(directory, pathname.slice(prefix.length));
    if (!file.startsWith(`${directory}${path.sep}`)) break;
    const content = await fs.readFile(file);
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream' });
    res.end(content);
    return;
  }
  res.writeHead(404).end();
}

async function measure(browser, origin, name) {
  const context = await browser.newContext({ locale: 'en-US', serviceWorkers: 'block' });
  try {
    const external = [];
    await context.route('**/*', route => {
      const url = route.request().url();
      if (url.startsWith(`${origin}/`)) return route.continue();
      external.push(url);
      return route.abort();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    const warnings = [];
    const resourceFailures = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', msg => {
      if (['warning', 'error'].includes(msg.type())) warnings.push(msg.text());
    });
    page.on('response', response => {
      if (response.status() >= 400) resourceFailures.push(new URL(response.url()).pathname);
    });
    await page.goto(`${origin}/${name}`);
    await page.evaluate(() => MathJax.startup.promise);
    await page.locator('#formula mjx-container').waitFor({ state: 'attached' });
    if (cases[name].speech !== false) {
      await page.locator('#formula [data-semantic-speech-none]').first().waitFor({ state: 'attached' });
    }
    await page.waitForLoadState('networkidle');

    const dom = await page.evaluate(() => {
      const { options } = MathJax.startup.document;
      const container = document.querySelector('#formula mjx-container');
      return {
        version: MathJax.version,
        renderer: container.getAttribute('jax'),
        explorer: options.enableExplorer,
        speechEnabled: options.enableSpeech,
        brailleEnabled: options.enableBraille,
        speech: [...new Set([container, ...container.querySelectorAll('[data-semantic-speech-none]')]
          .map(el => el.getAttribute('data-semantic-speech-none')).filter(Boolean))],
        assistiveMath: Boolean(container.querySelector('mjx-assistive-mml math')),
      };
    });
    const aria = await page.locator('#formula').ariaSnapshot();
    const session = await context.newCDPSession(page);
    const ax = await session.send('Accessibility.getFullAXTree');
    const images = ax.nodes.filter(node => !node.ignored && node.role?.value === 'image')
      .map(node => node.name?.value || '');
    const mathRoles = ax.nodes.filter(node => !node.ignored && /math/i.test(node.role?.value || ''))
      .map(node => [node.role.value, node.name?.value || '']);
    await page.evaluate(() => {
      window.testClicks = 0;
      document.getElementById('formula').addEventListener('click', () => window.testClicks++);
    });
    await page.locator('#formula mjx-container').click();
    const bubbledClicks = await page.evaluate(() => window.testClicks);
    return { name, dom, aria, images, mathRoles, bubbledClicks, errors, warnings, resourceFailures, external };
  } finally {
    await context.close();
  }
}

const speechError = "Cannot read properties of undefined (reading 'speech')";
const expectations = {
  'svg-on': [true, ['x plus 2, math'], [], false, true],
  'svg-off': [false, ['', ''], [speechError], false, true],
  'svg-declarative-off': [true, ['x plus 2, math'], [], false, true],
  'svg-off-explicit-speech': [false, ['', ''], [speechError], false, true],
  'chtml-off': [false, [], [speechError], false, true],
  'svg-assistive-mml': [false, [], [], true, false],
  'uncombined-svg-speech': [undefined, ['', ''], [], false, true],
};

function check(result) {
  const { name, dom, images, mathRoles, errors, warnings, resourceFailures, external, bubbledClicks } = result;
  const [explorer, expectedImages, expectedErrors, structuredMath, speech] = expectations[name];
  assert.equal(dom.version, '4.1.3', name);
  assert.equal(dom.explorer, explorer, name);
  assert.equal(dom.speechEnabled, speech, name);
  assert.equal(dom.speech.includes('x plus 2'), speech, name);
  assert.deepEqual(images, expectedImages, name);
  assert.deepEqual(errors, expectedErrors, name);
  assert.equal(dom.assistiveMath, structuredMath, name);
  assert.equal(mathRoles.some(([role]) => role === 'MathMLMath'), structuredMath, name);
  assert.equal(bubbledClicks, 1, name);
  assert.deepEqual([...warnings, ...resourceFailures, ...external], [], name);
}

async function main() {
  const executablePath = process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const selected = process.argv.slice(2);
  const names = selected.length ? selected : Object.keys(cases);
  for (const name of names) assert(Object.hasOwn(cases, name), `Unknown fixture ${name}`);
  const server = http.createServer((req, res) => {
    serve(req, res).catch(() => res.writeHead(404).end());
  });
  await new Promise((resolve, reject) => server.listen(0, '127.0.0.1', resolve).once('error', reject));
  try {
    const origin = `http://127.0.0.1:${server.address().port}`;
    const browser = await chromium.launch({ executablePath, headless: true });
    try {
      const results = [];
      for (const name of names) results.push(await measure(browser, origin, name));
      console.log(JSON.stringify({ browser: browser.version(), cases: results }, null, 2));
      for (const result of results) check(result);
    } finally {
      await browser.close();
    }
  } finally {
    await new Promise(resolve => server.close(resolve));
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
