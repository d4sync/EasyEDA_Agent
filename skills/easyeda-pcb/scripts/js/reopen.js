// save, close, open: EasyEDA keeps stale nets and pad boxes after scripted edits until the document is reloaded
const u = __CLI__.args.pcb, E = eda.dmt_EditorControl, t = await E.openDocument(u);
const s = await eda.pcb_Document.save(u); if (!s) throw new Error('save failed, tab left open');
await E.closeDocument(t); await new Promise(r => setTimeout(r, 1500));
const t2 = await E.openDocument(u); await E.waitForDocumentReady(t2); await new Promise(r => setTimeout(r, 2000)); return {saved: s};
