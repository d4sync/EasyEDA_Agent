await eda.dmt_EditorControl.openDocument(__CLI__.args.pcb); const s = await eda.pcb_Document.save(__CLI__.args.pcb); if (!s) throw new Error('save failed'); return s;
