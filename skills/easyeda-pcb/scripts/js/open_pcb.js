const t = await eda.dmt_EditorControl.openDocument(__CLI__.args.pcb);
if (!t) throw new Error('PCB tab did not open');
await eda.dmt_EditorControl.waitForDocumentReady(t); return t;
