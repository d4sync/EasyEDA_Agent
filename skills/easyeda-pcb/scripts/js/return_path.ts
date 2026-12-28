// Runs the PEEC solver of "Return Path" (github.com/d4sync/return_current_sim) without a browser. return_path.py bundles this file; @SIM@ becomes the folder of the simulator.
// node bundle.mjs job.json out.json      job: {zip | draft, stack, gnd, flip, loops:[{name, f?, quality, region, parts:[{id, a:[pads], b:[pads], model, params, dir}]}]}
import { readFileSync, writeFileSync } from 'node:fs'
import { buildBoard, readPackage } from '@SIM@/src/board/build'
import { GerberWriter } from '@SIM@/src/demo/writer'
import { checkLoop, simulate } from '@SIM@/src/solver/simulate'

const job = JSON.parse(readFileSync(process.argv[2], 'utf8')), H = job.draft?.h ?? 0
function draft(d: any): Uint8Array {
  const g = new GerberWriter(d.layers, d.w, d.h), Y = (y: number) => d.h - y, pts = (q: number[][]) => q.map(([x, y]) => [x, Y(y)] as [number, number])
  for (const it of d.items) {
    if (it[0] === 'area') g.region(it[2], it[1], pts(it[3]))
    if (it[0] === 'clear') { const x = it[2].map((p: number[]) => p[0]), y = it[2].map((p: number[]) => Y(p[1])); g.clearRect(it[1], Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)) }
  }
  for (const it of d.items) {
    if (it[0] === 'track') g.track(it[2], it[1], it[3], ...pts(it[4]))
    if (it[0] === 'pad') g.pad(it[4], it[3], it[1], String(it[2]), it[5], Y(it[6]), it[7], it[8])
    if (it[0] === 'via') { for (let l = 1; l < d.layers - 1; l++) if (it[1] !== d.plane) g.clearDisc(l, it[2], Y(it[3]), (it[5] ?? 0.6) + 0.4); g.via(it[1], it[2], Y(it[3]), it[4] ?? 0.3, it[5] ?? 0.6) }
  }
  return g.zip()
}
const b = buildBoard(readPackage([{ name: 'board.zip', data: job.zip ? new Uint8Array(readFileSync(job.zip)) : draft(job.draft) }]), job.stack), yy = (y: number) => (job.zip ? -y : H - y)
const gnd = b.nets.filter((n) => job.gnd.includes(n.name)).map((n) => n.id), out: any[] = [], round = (v: ArrayLike<number>, q = 1e3) => Array.from(v, (t) => Math.round(t * q) / q)
const ids = (L: string[]) => L.flatMap((s) => { const [ref, pin] = [s.slice(0, s.indexOf('.')), s.slice(s.indexOf('.') + 1)], hit = b.pads.filter((p) => p.ref === ref && (pin[0] === '@' ? b.nets[p.net].name === pin.slice(1) : p.pin === pin)); if (!hit.length) throw new Error('no pad ' + s); return hit.map((p) => p.id) })
for (const lo of job.loops) {
  try {
    const parts = lo.parts.map((p: any) => ({ id: p.id, label: p.id, a: ids(p.a), b: ids(p.b), model: p.model, params: p.params, dir: p.dir ?? 1 })), src = parts.find((p: any) => p.model === 'SRC')
    const spec = { parts, source: src.id, returnNets: gnd, f: lo.f, quality: lo.quality ?? 1, region: lo.region ?? 'auto' }, open = checkLoop((i) => b.pads[i].net, (n) => b.nets[n].name, spec as any)
    if (open) { out.push({ name: lo.name, error: open }); continue }
    const r = simulate(b, spec as any)
    out.push({ name: lo.name, f: r.f, L: r.Lpcb, Lideal: r.Lideal, Lfwd: r.Lfwd, Lret: r.Lret, Lvia: r.Lvia, Lparts: r.Lparts, R: r.Rpcb, area: r.area, areaTop: r.areaTop, lenFwd: r.lenFwd, lenRet: r.lenRet, spike: r.vSpike, emi: r.emi, residual: r.stats.residual, h: r.stats.h, ms: r.stats.ms,
      parts: r.parts.map((p) => [p.label, p.share]), findings: r.findings.map((q) => ({ ...q, y: q.y === undefined ? undefined : yy(q.y) })), lines: r.lines.map((l) => ({ x: round(l.x), y: round(l.y).map(yy), layer: Array.from(l.layer), role: Array.from(l.role) })) })
  } catch (e) { out.push({ name: lo.name, error: String((e as Error).message ?? e) }) }
}
writeFileSync(process.argv[3], JSON.stringify({ loops: out, warnings: b.warnings, nets: b.nets.length, pads: b.pads.length, stack: b.stackup }))
