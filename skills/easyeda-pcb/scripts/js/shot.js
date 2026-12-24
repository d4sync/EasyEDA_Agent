// real canvas pictures. args: {pcb, views:[[name, xc_mm, yc_mm, ratio]], layers:[visible ids], act}; ratio 10 = 1 px per mil. Layer visibility is put back afterwards.
const K = 1 / 0.0254, a = __CLI__.args, out = {}, L = eda.pcb_Layer, E = eda.dmt_EditorControl;
const b64 = async b => { const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s); };
await E.openDocument(a.pcb); const on = (await L.getAllLayers()).filter(l => l.layerStatus === 1).map(l => l.id);
try { await L.selectLayer(a.act); const off = on.filter(i => !a.layers.includes(i)); if (off.length) await L.setLayerInvisible(off); await L.setLayerVisible(a.layers);
  for (const [n, x, y, r] of a.views) { await E.zoomTo(x * K, -y * K, r); await new Promise(q => setTimeout(q, 650)); const b = await E.getCurrentRenderedAreaImage(); out[n] = b ? await b64(b) : null; } }
finally { await L.setLayerVisible(on); await eda.pcb_Document.zoomToBoardOutline(); }
return out;
