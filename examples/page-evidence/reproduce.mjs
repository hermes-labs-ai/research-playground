// Run from the pinned agentic-web checkout with the single test in README.md.
import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';

const pin = '295c757a81b70408c2fc8dce4f69ebde1fa45461';
if (execFileSync('git', ['rev-parse', 'HEAD'], { encoding: 'utf8' }).trim() !== pin)
  throw Error('Use the agentic-web commit in the README.');
const moduleAt = file => import(pathToFileURL(resolve('conformance', file)));
const { BatchRun } = await moduleAt('batch_run.mjs');
const { CsvTable } = await moduleAt('csv_table.mjs');
const original = BatchRun.prototype.run;
const output = resolve('replay-exports');

async function project(run, name) {
  const table = CsvTable.parse(await readFile(run.csvPath, 'utf8'));
  const fields = ['row', 'label', 'url', 'result', 'page_result'];
  const columns = fields.map(field => table[0].indexOf(field));
  if (columns.includes(-1)) throw Error('Unexpected export header.');
  const rows = table.map(row => columns.map(i => row[i]));
  await writeFile(join(output, name), CsvTable.format(rows), { flag: 'wx' });
}

// Keep the test's own synthetic inputs and stand-ins. Capture both exports
// before the upstream test removes its temporary directory.
BatchRun.prototype.run = async function () {
  const counts = await original.call(this);
  await mkdir(output);
  const files = new BatchRun({ ...this.options, filesOnly: true, out: this.options.out + '-files' },
    this.fetch, () => {});
  await original.call(files);
  await project(files, 'files.csv');
  await project(this, 'pages.csv');
  await writeFile(join(output, 'sites.txt'), await readFile(this.options.batch), { flag: 'wx' });
  return counts;
};
