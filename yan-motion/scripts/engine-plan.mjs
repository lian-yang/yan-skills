// Ask om's own parser where it puts every note of a score page. scorecheck.py --engine runs this with
// node and gives it the path of the engine's composer.js, the page and the scene times as JSON, read
// from the page the way the engine's renderComposed reads them. It only reads: nothing is rendered.
//
// Usage: node engine-plan.mjs /path/to/composer.js INDEX.html '{"hook":0,"turn":4}'
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const [lib, page, alignText] = process.argv.slice(2);
const { parseAbc, perform } = await import(pathToFileURL(lib).href);
const html = readFileSync(page, 'utf8').replace(/<!--[\s\S]*?-->/g, (c) => ' '.repeat(c.length));
const text = /<script\b[^>]*\sid\s*=\s*["']om-score["'][^>]*>([\s\S]*?)<\/script>/i.exec(html)?.[1] ?? html;
const score = parseAbc(text);
const align = JSON.parse(alignText || '{}');
const marked = {};
for (const cue of score.cues) if (cue.type === 'mark' && align[cue.name] != null) marked[cue.name] = align[cue.name];
// The same call renderComposed makes: a written score starts at 0.05 s unless a mark lines up with the film.
const perf = perform(score, { start: 0.05, seed: 1, align: Object.keys(marked).length ? marked : null });
process.stdout.write(JSON.stringify({
  start: perf.start,
  aligned: Object.keys(marked).length,
  tempoChanges: score.tempo.length - 1,
  rits: score.rits.length,
  fermatas: score.fermatas.length,
  breaths: score.breaths.length,
  // perform() makes one scheduled note per parsed event, in the event's order
  notes: score.events.map((event, i) => [event.voice, event.beat, perf.notes[i].t]),
}));
