"""step2mesh.py in.step out.npz : every solid of a STEP file as a named, coloured triangle mesh in mm. Needs cadquery-ocp (see fit3d.py).
A mesh already written for the same file is kept."""
import os, sys, time
import numpy as np


def convert(src, dst, tol=.08):
    if os.path.exists(dst) and os.path.getmtime(dst) > os.path.getmtime(src): return
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_ChildIterator, TDF_Label
    from OCP.TDataStd import TDataStd_Name
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_ColorSurf, XCAFDoc_ColorTool, XCAFDoc_DocumentTool, XCAFDoc_ShapeTool as ST
    t0 = time.time(); rd = STEPCAFControl_Reader(); rd.SetNameMode(True); rd.SetColorMode(True); rd.ReadFile(src); doc = TDocStd_Document(TCollection_ExtendedString('MDTV-XCAF')); rd.Transfer(doc); print('read %s in %.0f s' % (os.path.basename(src), time.time() - t0), flush=True)
    T, C, N, O = [], [], [], [0]; nt = [0]; face = getattr(TopoDS, 'Face_s', getattr(TopoDS, 'Face', None))

    def name(l):
        a = TDataStd_Name()
        try: return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), a) else ''
        except Exception: return ''

    def colour(l):
        q = Quantity_Color()
        for k in (XCAFDoc_ColorSurf, XCAFDoc_ColorGen):
            if XCAFDoc_ColorTool.GetColor_s(l, k, q): return tuple(int(255 * v) for v in q.Values(Quantity_TOC_sRGB))

    def faces(l):                                             # colours that belong to single faces
        D = {}; it = TDF_ChildIterator(l, False)
        while it.More():
            c = it.Value(); it.Next()
            if ST.IsSubShape_s(c) and colour(c):
                ex = TopExp_Explorer(ST.GetShape_s(c), TopAbs_FACE)
                while ex.More(): D[hash(ex.Current().Located(TopLoc_Location()))] = colour(c); ex.Next()
        return D

    def leaf(shape, path, own, D):
        BRepMesh_IncrementalMesh(shape, tol, False, .5, True); ex = TopExp_Explorer(shape, TopAbs_FACE)
        while ex.More():
            f = face(ex.Current()); loc = TopLoc_Location(); tr = BRep_Tool.Triangulation_s(f, loc)
            if tr is not None:
                M = loc.Transformation(); P = np.array([(q.X(), q.Y(), q.Z()) for q in (tr.Node(i + 1).Transformed(M) for i in range(tr.NbNodes()))], np.float32); I = np.array([tr.Triangle(i + 1).Get() for i in range(tr.NbTriangles())], np.int32) - 1
                T.append(P[I]); nt[0] += len(I); C.append(np.tile(np.array(D.get(hash(f.Located(TopLoc_Location())), own), np.uint8), (len(I), 1)))
            ex.Next()
        if nt[0] > O[-1]: N.append(path); O.append(nt[0])     # parts without a 3D model are empty solids

    def walk(l, loc, path, inh=None):
        s = l
        if ST.IsReference_s(l): r = TDF_Label(); ST.GetReferredShape_s(l, r); s = r; loc = loc.Multiplied(ST.GetLocation_s(l))
        p = path + '/' + (name(l) or name(s)); col = colour(l) or colour(s) or inh
        if ST.IsAssembly_s(s):
            it = TDF_ChildIterator(s, False)
            while it.More():
                if ST.IsComponent_s(it.Value()): walk(it.Value(), loc, p, col)
                it.Next()
        else: leaf(ST.GetShape_s(s).Moved(loc), p, col or (150, 150, 150), faces(s))
    root = XCAFDoc_DocumentTool.ShapesLabel_s(doc.Main()); it = TDF_ChildIterator(root, False)
    while it.More():
        l = it.Value(); it.Next()
        if ST.IsFree_s(l) and ST.IsShape_s(l): walk(l, TopLoc_Location(), '')
    A = np.concatenate(T); np.savez(dst, tri=A, rgb=np.concatenate(C), off=np.array(O), names=np.array(N)); lo, hi = A.reshape(-1, 3).min(0), A.reshape(-1, 3).max(0); print('%s: %d solids, %d triangles, x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f, %.0f s' % (dst, len(N), len(A), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], time.time() - t0))


if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    convert(sys.argv[1], sys.argv[2])
