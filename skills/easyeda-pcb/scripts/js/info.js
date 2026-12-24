const p = await eda.dmt_Project.getCurrentProjectInfo(); if (!p) return null;
return {project: p.uuid, name: p.friendlyName, pcbs: (await eda.dmt_Pcb.getAllPcbsInfo() || []).map(x => [x.uuid, x.name]), schematics: (await eda.dmt_Schematic.getAllSchematicsInfo() || []).map(x => [x.uuid, x.name])};
