// args: {name, about}: a new local project in EasyEDA's projects folder. The caller opens the file afterwards, EasyEDA then adds a schematic and a PCB.
const a = __CLI__.args, D = eda.dmt_Project; if (!/^[\w-]+$/.test(a.name)) throw new Error('use letters, digits, _ and - in the name');
const u = await D.createProject(a.name, a.name.toLowerCase().replace(/_/g, '-'), undefined, undefined, a.about || '', undefined, 'eprj3'); if (!u) throw new Error('project not created (does the name exist already?)');
return {project: u, folders: await eda.sys_FileSystem.getProjectsPaths()};
