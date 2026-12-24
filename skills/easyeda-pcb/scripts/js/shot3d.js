// args: {pcb, project, cameras:[camera|null], wait?}. Goes back to the PCB tab at the end: with the 3D tab active every PCB edit fails silently.
const T = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(null), ms))]), a = __CLI__.args, W = ms => new Promise(r => setTimeout(r, ms)), out = [];
try { const tab = await T(eda.dmt_EditorControl.openPcb3DPreview(a.pcb + '@' + a.project), 20000); if (!tab) throw new Error('3D tab did not open'); await W(a.wait || 3000);
  for (const cam of a.cameras) { if (cam) { await T(eda.pcb_3DPreview.setCamera(cam), 8000); await W(1500); }
    const b = await T(eda.dmt_EditorControl.getCurrentRenderedAreaImage(tab), 20000); if (!b) throw new Error('no 3D image');
    const u = new Uint8Array(await b.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); out.push(btoa(s)); }
  return out;
} finally { await eda.dmt_EditorControl.openDocument(a.pcb); }
