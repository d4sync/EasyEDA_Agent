// A file made by EasyEDA, fetched in slices because one answer may hold 8 MB at most. Read-only. Used by epcb.py grab().
// args {make: 'project' | 'ibom' | 'ipc356', name} -> {name, size}, kept in this window; then {from, len} -> base64 of that slice; {done: true} lets go of it.
const a = __CLI__.args, W = globalThis, make = {project: n => eda.sys_FileManager.getProjectFile(n), ibom: n => eda.pcb_ManufactureData.getInteractiveBomFile(n), ipc356: n => eda.pcb_ManufactureData.getIpcD356AFile(n)};
if (a.done) { delete W.__epcbFile; return true; }
if (a.make) { const f = await make[a.make](a.name); if (!f) return null; W.__epcbFile = new Uint8Array(await f.arrayBuffer()); return {name: f.name, size: W.__epcbFile.length}; }
if (!W.__epcbFile) throw new Error('the file is gone, make it again'); const u = W.__epcbFile.subarray(a.from, a.from + a.len); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s);
