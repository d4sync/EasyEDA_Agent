// 3D model of the board as STEP, fetched in slices. args {make:true} first, then {o, n}. Read-only.
const a = __CLI__.args, G = globalThis;
if (a.make) { const f = await eda.pcb_ManufactureData.get3DFile('board', 'step', ['Component Model'], 'Parts', false); if (!f) throw new Error('no 3D file returned'); G.__epcb3d = f; return {size: f.size}; }
if (!G.__epcb3d) throw new Error('call with make first'); const b = new Uint8Array(await G.__epcb3d.slice(a.o, a.o + a.n).arrayBuffer()); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); return btoa(s);
