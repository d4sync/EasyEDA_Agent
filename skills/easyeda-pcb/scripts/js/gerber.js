const g = await eda.pcb_ManufactureData.getGerberFile('gerber'); if (!g) throw new Error('no Gerber file returned (is the PCB tab active?)');
const u = new Uint8Array(await g.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode(...u.subarray(i, i + 32768)); return btoa(s);
