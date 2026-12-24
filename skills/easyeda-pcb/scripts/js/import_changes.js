const g = async () => (await eda.pcb_PrimitiveComponent.getAll()).map(c => c.getState_Designator()), b = await g(), r = await eda.pcb_Document.importChanges(__CLI__.args.pcb, true), a = await g();
return {ok: r, before: b.length, after: a.length, added: a.filter(x => !b.includes(x)), removed: b.filter(x => !a.includes(x))};
