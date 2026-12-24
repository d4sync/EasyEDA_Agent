// The schematic check runs on the document in front, so a page of this schematic is brought there first.
const A = __CLI__.args, s = (await eda.dmt_Schematic.getAllSchematicsInfo()).find(q => q.name === A.schematic), p = (await eda.dmt_Schematic.getAllSchematicPagesInfo()).find(q => s && q.parentSchematicUuid === s.uuid);
if (!p) throw new Error('no page in schematic ' + A.schematic); await eda.dmt_EditorControl.openDocument(p.uuid); await new Promise(r => setTimeout(r, 800));
try { await eda.sch_Document.waitForAllDocsConsistent(); } catch (e) {}
return await eda.sch_Drc.check(true, false, true);
