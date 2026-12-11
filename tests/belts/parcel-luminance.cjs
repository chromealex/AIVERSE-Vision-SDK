// Stratify recognition errors using the original evaluation raster only after inference.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {raster, evaluate} = require('./mask-metrics.cjs');
const {decode} = require('./mask-coverage.cjs');

const [dataset, prior, candidate] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(path.join(dataset, file)));
const rows = file => fs.readFileSync(file, 'utf8').trimEnd().split('\n').map(JSON.parse);
const names = read('names.json');
const polygons = read('polygons.json');
const rgb = fs.readFileSync(path.join(dataset, 'test.rgb'));
const before = rows(prior), after = rows(candidate);
const side = 304;
assert.equal(rgb.length, names.length * side * side * 3);
for (const list of [polygons, before, after]) assert.equal(list.length, names.length);
const counts = {};
function add(group, was, now) {
    const row = counts[group] ??= {references:0, retained:0, gained:0, lost:0, missedBoth:0};
    row.references++;
    row[was ? (now ? 'retained' : 'lost') : (now ? 'gained' : 'missedBoth')]++;
}
for (const [i, name] of names.entries()) {
    const refs = polygons[i].map(raster);
    const [old, next] = [before[i], after[i]].map(row => {
        assert.equal(row.image, name);
        const found = refs.map(() => false);
        evaluate(refs, decode(row.runs).masks, found);
        return found;
    });
    const offset = i * side * side * 3;
    const occupied = new Uint8Array(side * side);
    for (const pixels of refs) for (const pixel of pixels) occupied[pixel] = 1;
    const luminance = pixel => {
        const k = offset + pixel * 3;
        return .299 * rgb[k] + .587 * rgb[k+1] + .114 * rgb[k+2];
    };
    for (const [j, pixels] of refs.entries()) {
        add('all', old[j], next[j]);
        if (!pixels.length) continue;
        let sum = 0;
        const background = new Set();
        for (const pixel of pixels) {
            sum += luminance(pixel);
            const x = pixel % side, y = Math.floor(pixel / side);
            for (const neighbor of [x >= 4 ? pixel-4 : -1, x < side-4 ? pixel+4 : -1,
                                    y >= 4 ? pixel-4*side : -1, y < side-4 ? pixel+4*side : -1]) {
                if (neighbor >= 0 && !occupied[neighbor]) background.add(neighbor);
            }
        }
        const mean = sum / pixels.length;
        if (background.size >= 20) {
            let outer = 0;
            for (const pixel of background) outer += luminance(pixel);
            if (Math.abs(mean - outer / background.size) <= 16) {
                add('lowContrast', old[j], next[j]);
                if (mean < 64) add('darkLowContrast', old[j], next[j]);
            }
        }
        add(mean < 64 ? 'dark' : mean < 128 ? 'medium' : 'bright', old[j], next[j]);
    }
}
console.log(JSON.stringify(counts));
