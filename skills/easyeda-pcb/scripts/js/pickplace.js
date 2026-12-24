// pick-and-place table as EasyEDA exports it (UTF-16 tab separated), returned as text. Read-only.
const f = await eda.pcb_ManufactureData.getPickAndPlaceFile('pos', 'csv', 'mm'); if (!f) throw new Error('no pick-and-place file'); const b = new Uint8Array(await f.arrayBuffer()); return new TextDecoder(b[0] === 255 ? 'utf-16le' : 'utf-8').decode(b);
