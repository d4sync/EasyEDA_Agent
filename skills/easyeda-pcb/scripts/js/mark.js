// args: {x, y, r} in mm, front view: a ring on the canvas for the owner; without x the marks are taken away. Nothing is written into the board.
const a = __CLI__.args, E = eda.dmt_EditorControl, M = 1 / 0.0254; if (a.x === undefined) return await E.removeIndicatorMarkers();
return await E.generateIndicatorMarkers([{type: 'circle', x: a.x * M, y: -a.y * M, r: (a.r || 3) * M}], {r: 255, g: 60, b: 0, alpha: 255}, 12, true);
