const a = __CLI__.args, p = (await eda.dmt_Schematic.getAllSchematicPagesInfo()).find(x => x.name === a.page); if (!p) throw new Error('no page ' + a.page);
const t = await eda.dmt_EditorControl.openDocument(p.uuid); await eda.dmt_EditorControl.waitForDocumentReady(t); await eda.dmt_EditorControl.zoomToAllPrimitives(t);
const f = await eda.sch_ManufactureData.getPngFile('page.png', {width: a.width || 2400}); if (!f) throw new Error('no picture');
const u = new Uint8Array(await f.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s);
