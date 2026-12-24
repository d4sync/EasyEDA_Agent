const flat = [], walk = n => { if (Array.isArray(n)) return n.forEach(walk); if (n && typeof n === 'object') { const k = n.children || n.list || n.items || n.errors; k ? walk(k) : flat.push(n); } };
walk(await eda.pcb_Drc.check(true, false, true));
return flat.map(e => { const x = (e.explanation || {}).param; return [e.errorType, e.errorObjType, (e.obj1 || {}).suffix || '', (e.obj2 || {}).suffix || '', e.layer || '', x ? x.minDistance + ' ' + x.shouldBe : '', e.pos ? [+(e.pos.x * 0.254).toFixed(2), +(-e.pos.y * 0.254).toFixed(2)] : null]; });
