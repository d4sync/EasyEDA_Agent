// args.q: many searches at once -> {search: [[LCSC number, name, footprint], ...]}. Only parts with a real LCSC number, args.n of each. Read-only.
const a = __CLI__.args, out = {};
for (const q of a.q) { try { const d = await eda.lib_Device.search(q, undefined, undefined, undefined, 12, 1); out[q] = (d || []).map(x => { const o = x.otherProperty || {}; return [o['Supplier Part'] || x.supplierId || '', x.name, (x.footprint || {}).name || o['Supplier Footprint'] || '']; }).filter(r => /^C\d{3,}$/.test(r[0])).slice(0, a.n || 4); } catch (e) { out[q] = String(e); } }
return out;
