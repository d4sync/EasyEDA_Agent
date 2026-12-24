// the net list of the whole schematic as EasyEDA exports it (JSON text). A schematic page must be the active tab. Read-only.
const a = __CLI__.args, s = (await eda.dmt_Schematic.getAllSchematicsInfo()).find(x => x.name === a.schematic), pg = (await eda.dmt_Schematic.getAllSchematicPagesInfo()).find(p => !s || p.parentSchematicUuid === s.uuid); if (!pg) throw new Error('the project has no schematic page');
const t = await eda.dmt_EditorControl.openDocument(pg.uuid); await eda.dmt_EditorControl.waitForDocumentReady(t); try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
const f = await eda.sch_ManufactureData.getNetlistFile('board.net'); if (a.pcb) await eda.dmt_EditorControl.openDocument(a.pcb); if (!f) throw new Error('no net list'); return await f.text();
