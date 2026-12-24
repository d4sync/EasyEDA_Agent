"""small helper for 45-degree elbows: d(a, b) = diagonal first, then straight; s(a, b) = straight first, then diagonal"""
def d(a, b):
    dx, dy = b[0]-a[0], b[1]-a[1]; k = min(abs(dx), abs(dy)); return (round(a[0]+k*(dx > 0 or -1), 4), round(a[1]+k*(dy > 0 or -1), 4))
def s(a, b): return d(b, a)
