// args {names:['pcb_Drc.check', ...]}: which of the functions our snippets use are missing in the running client
const miss = []; for (const n of __CLI__.args.names) { const [c, m] = n.split('.'); if (!eda[c] || typeof eda[c][m] !== 'function') miss.push(n); } return {missing: miss, checked: __CLI__.args.names.length};
