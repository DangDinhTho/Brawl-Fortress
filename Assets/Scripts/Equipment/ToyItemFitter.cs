using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Workshop cosmetics on a toy character, second step after the per-bone fit (ToyCharacterSet.itemFit, AlignBones.Setup):
/// the box fit puts an item roughly on the toy body part, but clothes (coats, kilts, boots) still sank into the toy's own
/// painted clothes. Here each item vertex is carried from the old body's surface onto the toy body's surface: the old
/// surface point nearest to it is projected along its normal onto the toy surface, and the vertex moves by the same
/// amount, so it keeps its distance to the body (a thick coat stays thick, a hat brim keeps its gap). The moves are
/// smoothed over the item, then anything still inside the toy body (or poking through between the item's vertices) is
/// pushed out by a small margin. All in the toy body's rest space from the bind poses, so the result does not depend on
/// the pose and is cached per (character, item mesh): one fitted copy of a mesh is shared by every character of that
/// class. The character itself is not changed.
/// Needs readable meshes: the item meshes, the toy body and the old body renderers kept in the toy prefab.
/// </summary>
// v2: real-gap clamp against the fit scale's thickness inflation
public static class ToyItemFitter
{
    /// <summary>Points + normals with two lookups: a coarse nearest-point field (every cell of a padded grid stores
    /// about its nearest point: a far query costs 27 cells) and fine buckets (points per cell) to make near answers exact.</summary>
    class Body
    {
        public Vector3[] points;
        public Vector3[] normals;
        // coarse field
        public Vector3 origin;
        public float cell;
        public int nx, ny, nz;
        public int[] nearest;
        // fine buckets
        public Vector3 bOrigin;
        public float bCell;
        public int bx, by, bz;
        public int[] bStart, bItems;
    }

    class CharacterData
    {
        public Dictionary<string, Matrix4x4> toyBindInverse = new Dictionary<string, Matrix4x4>();
        public Dictionary<string, Matrix4x4> fit = new Dictionary<string, Matrix4x4>();
        public Body toy, old;
        public float height;
        public Vector3 headCentre; // centre of the toy body's head part: rigid head items grow about it
    }

    static readonly Dictionary<string, CharacterData> characters = new Dictionary<string, CharacterData>();
    static readonly Dictionary<string, Mesh> fitted = new Dictionary<string, Mesh>();

    /// <summary>Forgets the fitted meshes (editor: after rebuilding a toy body or changing the fit).</summary>
    public static void ClearCache() { characters.Clear(); fitted.Clear(); }

    /// <summary>Editor diagnostics: what the last fitted mesh did.</summary>
    public static string LastReport = "";

    // all distances are x the toy body's height
    const float Margin = 0.008f;      // smallest gap kept between an item and the toy surface
    const float MaxTransfer = 0.15f;  // an old surface point moves at most this far onto the toy surface
    const float FieldPad = 0.2f;      // the coarse nearest-point field reaches this far around a body
    const float FieldCell = 0.035f;
    const float BucketCell = 0.02f;
    const float Refine = 0.03f;       // answers nearer than this are made exact with the buckets

    /// <summary>Swaps each item renderer's mesh for its fitted copy. bindParents: item bone name -> its parent's name in
    /// the item prefab (taken before AlignBones moves the bones), so item-only bones (coat flaps...) follow their
    /// nearest bone that the toy skeleton has.</summary>
    public static void Fit(SkinnedMeshRenderer[] itemRenderers, Transform skeletonRoot, ToyCharacterSet.Entry entry,
        float toyScale, Dictionary<string, string> bindParents)
    {
        var data = GetCharacter(skeletonRoot, entry, toyScale);
        if (data == null) return;
        foreach (var r in itemRenderers)
        {
            var mesh = r.sharedMesh;
            if (mesh == null || !mesh.isReadable) continue;
            string key = entry.skeleton + "/" + mesh.GetInstanceID();
            if (!fitted.TryGetValue(key, out var result))
            {
                result = FitMesh(mesh, r.bones, data, bindParents) ?? mesh;
                fitted[key] = result;
            }
            r.sharedMesh = result;
        }
    }

    static CharacterData GetCharacter(Transform skeletonRoot, ToyCharacterSet.Entry entry, float toyScale)
    {
        if (characters.TryGetValue(entry.skeleton, out var data)) return data;
        characters[entry.skeleton] = null; // one try per session
        Transform root = skeletonRoot.parent != null ? skeletonRoot.parent : skeletonRoot;
        SkinnedMeshRenderer toyBody = null;
        var oldBody = new List<SkinnedMeshRenderer>();
        foreach (var r in root.GetComponentsInChildren<SkinnedMeshRenderer>(true))
        {
            if (r.name == "ToyBody") toyBody = r;
            else if (entry.oldBody != null && System.Array.IndexOf(entry.oldBody, r.name) >= 0) oldBody.Add(r);
        }
        if (toyBody == null || toyBody.sharedMesh == null || !toyBody.sharedMesh.isReadable || oldBody.Count == 0) return null;

        data = new CharacterData();
        var toyMesh = toyBody.sharedMesh;
        var bind = toyMesh.bindposes;
        for (int i = 0; i < toyBody.bones.Length && i < bind.Length; i++)
            if (toyBody.bones[i] != null) data.toyBindInverse[toyBody.bones[i].name] = bind[i].inverse;
        if (entry.itemFit != null)
            foreach (var f in entry.itemFit) data.fit[f.bone] = Matrix4x4.TRS(f.offset, Quaternion.identity, f.scale * toyScale);
        var size = toyMesh.bounds.size; // the mesh may lie along any axis: its longest side is the height
        data.height = Mathf.Max(Mathf.Max(size.x, size.y), Mathf.Max(size.z, 1e-6f));
        data.toy = MakeBody(toyMesh.vertices, toyMesh.normals, data.height * FieldCell, data.height * FieldPad, data.height * BucketCell);
        {
            int head = System.Array.FindIndex(toyBody.bones, t => t != null && t.name == "bip_head");
            var tw = toyMesh.boneWeights; var tv = toyMesh.vertices;
            Vector3 sum = Vector3.zero; int count = 0;
            for (int i = 0; i < tv.Length && i < tw.Length; i++)
                if (tw[i].boneIndex0 == head && tw[i].weight0 >= 0.5f) { sum += tv[i]; count++; }
            data.headCentre = count > 0 ? sum / count : Vector3.zero;
        }

        var points = new List<Vector3>();
        var normals = new List<Vector3>();
        foreach (var r in oldBody)
        {
            var m = r.sharedMesh;
            if (m == null || !m.isReadable) continue;
            var mats = BoneMatrices(m.bindposes, r.bones, data, null);
            var v = m.vertices; var n = m.normals; var w = m.boneWeights;
            if (n.Length != v.Length || w.Length != v.Length) continue;
            for (int i = 0; i < v.Length; i++)
            {
                if (!Blend(mats, w[i], out var M)) continue;
                points.Add(M.MultiplyPoint3x4(v[i]));
                normals.Add(M.MultiplyVector(n[i]).normalized); // fit scales are mild: no inverse transpose needed
            }
        }
        if (points.Count == 0) return null;
        data.old = MakeBody(points.ToArray(), normals.ToArray(), data.height * FieldCell, data.height * FieldPad, data.height * BucketCell);
        characters[entry.skeleton] = data;
        return data;
    }

    /// <summary>Per bone of a mesh: its rest-space bone matrix mapped into the toy body's rest space through the fit
    /// (toyBind^-1 * fit * bind), or invalid (m33 = 0) when neither the bone nor an ancestor is on the toy skeleton.</summary>
    static Matrix4x4[] BoneMatrices(Matrix4x4[] bind, Transform[] bones, CharacterData data, Dictionary<string, string> bindParents)
    {
        var index = new Dictionary<string, int>();
        for (int i = 0; i < bones.Length; i++) if (bones[i] != null) index[bones[i].name] = i;
        var mats = new Matrix4x4[bones.Length];
        for (int i = 0; i < bones.Length && i < bind.Length; i++)
        {
            mats[i] = Matrix4x4.zero;
            if (bones[i] == null) continue;
            string name = bones[i].name;
            int bindIndex = i;
            // an item-only bone (no such bone on the toy) rides on its nearest ancestor that has one
            for (int guard = 0; guard < 16 && !data.toyBindInverse.ContainsKey(name); guard++)
            {
                if (bindParents == null || !bindParents.TryGetValue(name, out var parent) || parent == null) { name = null; break; }
                name = parent;
                bindIndex = index.TryGetValue(name, out var pi) ? pi : -1;
            }
            if (name == null || bindIndex < 0 || !data.toyBindInverse.TryGetValue(name, out var toyInv)) continue;
            Matrix4x4 f = data.fit.TryGetValue(name, out var ff) ? ff : Matrix4x4.identity;
            mats[i] = toyInv * f * bind[bindIndex];
        }
        return mats;
    }

    static bool Blend(Matrix4x4[] mats, BoneWeight w, out Matrix4x4 M)
    {
        M = Matrix4x4.zero;
        float total = 0f;
        Add(mats, w.boneIndex0, w.weight0, ref M, ref total);
        Add(mats, w.boneIndex1, w.weight1, ref M, ref total);
        Add(mats, w.boneIndex2, w.weight2, ref M, ref total);
        Add(mats, w.boneIndex3, w.weight3, ref M, ref total);
        if (total < 0.5f) return false;
        float s = 1f / total;
        M.m00 *= s; M.m01 *= s; M.m02 *= s; M.m03 *= s; M.m10 *= s; M.m11 *= s; M.m12 *= s; M.m13 *= s;
        M.m20 *= s; M.m21 *= s; M.m22 *= s; M.m23 *= s; M.m30 *= s; M.m31 *= s; M.m32 *= s; M.m33 *= s;
        return true;
    }

    static void Add(Matrix4x4[] mats, int bone, float weight, ref Matrix4x4 M, ref float total)
    {
        if (weight <= 0f || bone < 0 || bone >= mats.Length) return;
        ref Matrix4x4 b = ref mats[bone];
        if (b.m33 == 0f) return;
        // field by field: the Matrix4x4 indexer is slow on Mono
        M.m00 += b.m00 * weight; M.m01 += b.m01 * weight; M.m02 += b.m02 * weight; M.m03 += b.m03 * weight;
        M.m10 += b.m10 * weight; M.m11 += b.m11 * weight; M.m12 += b.m12 * weight; M.m13 += b.m13 * weight;
        M.m20 += b.m20 * weight; M.m21 += b.m21 * weight; M.m22 += b.m22 * weight; M.m23 += b.m23 * weight;
        M.m30 += b.m30 * weight; M.m31 += b.m31 * weight; M.m32 += b.m32 * weight; M.m33 += b.m33 * weight;
        total += weight;
    }

    /// <summary>The coarse field: seeded with each point's own cell, then spread by forward / backward raster sweeps
    /// (each cell takes the best of its already-swept neighbours' candidates, measured from its centre). cell 0: buckets
    /// only.</summary>
    static Body MakeBody(Vector3[] points, Vector3[] normals, float cell, float padding, float bucketCell)
    {
        var b = new Body { points = points, normals = normals, cell = cell };
        int count = points.Length;
        var px = new float[count]; var py = new float[count]; var pz = new float[count];
        Vector3 lo = points[0], hi = points[0];
        for (int i = 0; i < count; i++)
        {
            var p = points[i]; px[i] = p.x; py[i] = p.y; pz[i] = p.z;
            lo = Vector3.Min(lo, p); hi = Vector3.Max(hi, p);
        }
        MakeBuckets(b, lo, hi, bucketCell, px, py, pz);
        if (cell <= 0f) return b;
        lo -= Vector3.one * padding; hi += Vector3.one * padding;
        b.origin = lo;
        int nx = b.nx = Mathf.CeilToInt((hi.x - lo.x) / cell) + 1;
        int ny = b.ny = Mathf.CeilToInt((hi.y - lo.y) / cell) + 1;
        int nz = b.nz = Mathf.CeilToInt((hi.z - lo.z) / cell) + 1;
        var near = new int[nx * ny * nz];
        var best = new float[near.Length];
        for (int c = 0; c < near.Length; c++) { near[c] = -1; best[c] = float.MaxValue; }
        float ox = lo.x + 0.5f * cell, oy = lo.y + 0.5f * cell, oz = lo.z + 0.5f * cell;
        for (int i = 0; i < count; i++)
        {
            int x = Mathf.Clamp((int)((px[i] - lo.x) / cell), 0, nx - 1), y = Mathf.Clamp((int)((py[i] - lo.y) / cell), 0, ny - 1), z = Mathf.Clamp((int)((pz[i] - lo.z) / cell), 0, nz - 1);
            int c = (x * ny + y) * nz + z;
            float dx = px[i] - (ox + x * cell), dy = py[i] - (oy + y * cell), dz = pz[i] - (oz + z * cell);
            float d = dx * dx + dy * dy + dz * dz;
            if (d < best[c]) { best[c] = d; near[c] = i; }
        }
        for (int round = 0; round < 2; round++)
            for (int sgn = 1; sgn >= -1; sgn -= 2)
            {
                int xs = sgn > 0 ? 0 : nx - 1, xe = sgn > 0 ? nx : -1;
                int ys = sgn > 0 ? 0 : ny - 1, ye = sgn > 0 ? ny : -1;
                int zs = sgn > 0 ? 0 : nz - 1, ze = sgn > 0 ? nz : -1;
                for (int x = xs; x != xe; x += sgn)
                for (int y = ys; y != ye; y += sgn)
                for (int z = zs; z != ze; z += sgn)
                {
                    int c = (x * ny + y) * nz + z;
                    float cxp = ox + x * cell, cyp = oy + y * cell, czp = oz + z * cell;
                    float bd = best[c]; int bi = near[c];
                    for (int dx = -1; dx <= 0; dx++)
                    for (int dy = -1; dy <= 1; dy++)
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        if (dx == 0 && (dy > 0 || (dy == 0 && dz >= 0))) continue; // the 13 neighbours already swept
                        int X = x + dx * sgn, Y = y + dy * sgn, Z = z + dz * sgn;
                        if (X < 0 || Y < 0 || Z < 0 || X >= nx || Y >= ny || Z >= nz) continue;
                        int cand = near[(X * ny + Y) * nz + Z];
                        if (cand < 0 || cand == bi) continue;
                        float ex = px[cand] - cxp, ey = py[cand] - cyp, ez = pz[cand] - czp;
                        float d = ex * ex + ey * ey + ez * ez;
                        if (d < bd) { bd = d; bi = cand; }
                    }
                    best[c] = bd; near[c] = bi;
                }
            }
        b.nearest = near;
        return b;
    }

    static void MakeBuckets(Body b, Vector3 lo, Vector3 hi, float cell, float[] px, float[] py, float[] pz)
    {
        b.bOrigin = lo; b.bCell = cell;
        b.bx = Mathf.Max(1, Mathf.CeilToInt((hi.x - lo.x) / cell) + 1);
        b.by = Mathf.Max(1, Mathf.CeilToInt((hi.y - lo.y) / cell) + 1);
        b.bz = Mathf.Max(1, Mathf.CeilToInt((hi.z - lo.z) / cell) + 1);
        int cells = b.bx * b.by * b.bz, count = px.Length;
        var cellOf = new int[count];
        var start = new int[cells + 1];
        for (int i = 0; i < count; i++)
        {
            int c = (Mathf.Min((int)((px[i] - lo.x) / cell), b.bx - 1) * b.by + Mathf.Min((int)((py[i] - lo.y) / cell), b.by - 1)) * b.bz + Mathf.Min((int)((pz[i] - lo.z) / cell), b.bz - 1);
            cellOf[i] = c; start[c + 1]++;
        }
        for (int c = 0; c < cells; c++) start[c + 1] += start[c];
        b.bStart = (int[])start.Clone();
        b.bItems = new int[count];
        for (int i = 0; i < count; i++) b.bItems[start[cellOf[i]]++] = i;
    }

    /// <summary>Nearest point within reach from the buckets (growing shells of cells), or -1.</summary>
    static int NearestInBuckets(Body b, Vector3 p, float reach, int best = -1)
    {
        Vector3 q = p - b.bOrigin;
        int cx = Mathf.FloorToInt(q.x / b.bCell), cy = Mathf.FloorToInt(q.y / b.bCell), cz = Mathf.FloorToInt(q.z / b.bCell);
        float bestD = best >= 0 ? Mathf.Min((b.points[best] - p).sqrMagnitude, reach * reach) : reach * reach;
        int rings = Mathf.CeilToInt(reach / b.bCell);
        var pts = b.points;
        for (int ring = 0; ring <= rings; ring++)
        {
            int x0 = Mathf.Max(cx - ring, 0), x1 = Mathf.Min(cx + ring, b.bx - 1);
            int y0 = Mathf.Max(cy - ring, 0), y1 = Mathf.Min(cy + ring, b.by - 1);
            int z0 = Mathf.Max(cz - ring, 0), z1 = Mathf.Min(cz + ring, b.bz - 1);
            for (int x = x0; x <= x1; x++)
            for (int y = y0; y <= y1; y++)
            {
                bool edgeXY = x == cx - ring || x == cx + ring || y == cy - ring || y == cy + ring;
                int baseIndex = (x * b.by + y) * b.bz;
                for (int z = z0; z <= z1; z++)
                {
                    if (!edgeXY && z != cz - ring && z != cz + ring) { z = cz + ring - 1; continue; } // done in an earlier ring
                    int c = baseIndex + z;
                    for (int k = b.bStart[c], e = b.bStart[c + 1]; k < e; k++)
                    {
                        int i = b.bItems[k];
                        float dx = pts[i].x - p.x, dy = pts[i].y - p.y, dz = pts[i].z - p.z;
                        float d = dx * dx + dy * dy + dz * dz;
                        if (d < bestD) { bestD = d; best = i; }
                    }
                }
            }
            if (best >= 0 && bestD <= (ring * b.bCell) * (ring * b.bCell)) break; // nothing nearer in a farther ring
        }
        return best;
    }

    /// <summary>Nearest body point: the coarse field's candidates of the 27 cells around p, made exact with the buckets
    /// when near. -1 outside the field.</summary>
    static int Nearest(Body b, Vector3 p, float refine)
    {
        Vector3 q = p - b.origin;
        int cx = Mathf.FloorToInt(q.x / b.cell), cy = Mathf.FloorToInt(q.y / b.cell), cz = Mathf.FloorToInt(q.z / b.cell);
        if (cx < 0 || cy < 0 || cz < 0 || cx >= b.nx || cy >= b.ny || cz >= b.nz) return -1;
        int best = -1; float bestD = float.MaxValue;
        for (int x = Mathf.Max(cx - 1, 0); x <= Mathf.Min(cx + 1, b.nx - 1); x++)
        for (int y = Mathf.Max(cy - 1, 0); y <= Mathf.Min(cy + 1, b.ny - 1); y++)
        for (int z = Mathf.Max(cz - 1, 0); z <= Mathf.Min(cz + 1, b.nz - 1); z++)
        {
            int i = b.nearest[(x * b.ny + y) * b.nz + z];
            if (i < 0) continue;
            float d = (b.points[i] - p).sqrMagnitude;
            if (d < bestD) { bestD = d; best = i; }
        }
        if (best >= 0 && bestD < refine * refine) best = NearestInBuckets(b, p, Mathf.Sqrt(bestD) + 1e-6f, best);
        return best;
    }

    /// <summary>Where the line from an old surface point along its normal meets the toy surface (a few Newton steps on
    /// the toy's signed distance, measured from its nearest point's tangent plane).</summary>
    static Vector3 Project(CharacterData data, Vector3 from, Vector3 normal)
    {
        float limit = MaxTransfer * data.height;
        float t = 0f;
        for (int it = 0; it < 6; it++)
        {
            Vector3 x = from + normal * t;
            int q = Nearest(data.toy, x, Refine * data.height);
            if (q < 0) break;
            Vector3 tn = data.toy.normals[q];
            float s = Vector3.Dot(x - data.toy.points[q], tn);
            float cos = Vector3.Dot(normal, tn);
            if (cos < 0.25f) break; // the line runs along the toy surface: no reliable hit
            float step = -s / cos;
            t = Mathf.Clamp(t + step, -limit, limit);
            if (Mathf.Abs(step) < data.height * 0.001f) break;
        }
        return from + normal * t;
    }

    static Mesh FitMesh(Mesh mesh, Transform[] bones, CharacterData data, Dictionary<string, string> bindParents)
    {
        var verts = mesh.vertices;
        var weights = mesh.boneWeights;
        if (weights.Length != verts.Length) return null;
        var mats = BoneMatrices(mesh.bindposes, bones, data, bindParents);
        float h = data.height, margin = Margin * h;

        // weld vertices at the same spot (uv seams) so they move together
        var groupOf = new int[verts.Length];
        var groupKey = new Dictionary<Vector3Int, int>();
        var groups = new List<int>(); // first vertex of each group
        float weld = 1e5f / Mathf.Max(mesh.bounds.size.magnitude, 1e-9f); // same spot = within 1e-5 of the mesh size
        for (int i = 0; i < verts.Length; i++)
        {
            var k = new Vector3Int(Mathf.RoundToInt(verts[i].x * weld), Mathf.RoundToInt(verts[i].y * weld), Mathf.RoundToInt(verts[i].z * weld));
            if (!groupKey.TryGetValue(k, out int g)) { g = groups.Count; groupKey[k] = g; groups.Add(i); }
            groupOf[i] = g;
        }
        int n = groups.Count;
        var neighbours = new List<int>[n];
        var tris = mesh.triangles;
        for (int k = 0; k < tris.Length; k += 3)
            for (int e = 0; e < 3; e++)
            {
                int a = groupOf[tris[k + e]], b = groupOf[tris[k + (e + 1) % 3]];
                if (a == b) continue;
                (neighbours[a] ??= new List<int>()).Add(b);
                (neighbours[b] ??= new List<int>()).Add(a);
            }

        var M = new Matrix4x4[n];
        var ok = new bool[n];
        var pos = new Vector3[n];
        var move = new Vector3[n];
        var rigid = new bool[n];
        var maxGap = new float[n]; // the vertex's REAL gap to the body (descaled) + margin; -1 = unknown
        for (int g = 0; g < n; g++) maxGap[g] = -1f;
        var onHead = HeadBones(bones, bindParents);
        for (int g = 0; g < n; g++)
        {
            var w = weights[groups[g]];
            if (!Blend(mats, w, out M[g])) continue;
            ok[g] = true;
            pos[g] = M[g].MultiplyPoint3x4(verts[groups[g]]);
            // hats, masks, glasses are rigid: carrying each vertex over the toy's big round head bent them out of shape
            // (black inside faces showing); the per-bone fit and the push-out below place them well enough
            rigid[g] = w.boneIndex0 < onHead.Length && onHead[w.boneIndex0] && w.weight0 >= 0.5f;
            if (rigid[g]) continue;
            // 1. carry the vertex with its nearest old surface point onto the toy surface
            int o = Nearest(data.old, pos[g], Refine * data.height);
            if (o < 0) continue;
            Vector3 op = data.old.points[o], on = data.old.normals[o];
            move[g] = Project(data, op, on) - op;
            // the per-bone fit scale (x1.6-4 on the torso) also stretched the item's DISTANCE to the body: a 3 cm
            // coat on a x2.5-wide toy chest became 7.5 cm thick and the coats ballooned at the belly (Tho, 5 Dec
            // 2026). Shrink the outward gap back to the item's own thickness: divide it by the fit's stretch along
            // the surface normal (|M^-1 * on| = 1/stretch: the bind parts of M are rigid, only the fit scales).
            float along = Vector3.Dot(pos[g] - op, on);
            float inv = M[g].inverse.MultiplyVector(on).magnitude;
            maxGap[g] = Mathf.Max(0f, along * inv) + margin;
            if (along > 0f && inv < 0.95f) move[g] -= on * (along * (1f - inv));
        }
        Smooth(move, ok, neighbours, null, null, 8);
        for (int g = 0; g < n; g++) if (rigid[g]) move[g] = Vector3.zero;
        // the smoothing bleeds the chest's big outward carries over the rest of a coat: nothing above ever pulls a
        // vertex back IN, so coats sat far off the belly. Clamp every soft vertex to its own real gap: no farther
        // from the toy surface than it sat from the old body (descaled), + margin. A drape (kilt, bag) keeps its
        // own big gap; a vertex inside the body (gap 0 + margin ahead of it) is step 2's job and is left alone.
        int clamped = 0; float maxPull = 0f, sumGap = 0f, sumD = 0f; int gapCount = 0;
        for (int g = 0; g < n; g++)
        {
            if (!ok[g] || rigid[g] || maxGap[g] < 0f) continue;
            Vector3 p = pos[g] + move[g];
            int t = Nearest(data.toy, p, Refine * data.height);
            if (t < 0) continue;
            Vector3 tn = data.toy.normals[t];
            float d = Vector3.Dot(p - data.toy.points[t], tn);
            sumGap += maxGap[g]; sumD += d; gapCount++;
            if (d > maxGap[g]) { move[g] -= tn * (d - maxGap[g]); clamped++; maxPull = Mathf.Max(maxPull, d - maxGap[g]); }
        }
        string clampReport = $", clamped {clamped} (max {maxPull / h:F3} h, mean gap {(gapCount > 0 ? sumGap / gapCount / h : 0):F3} h, mean d {(gapCount > 0 ? sumD / gapCount / h : 0):F3} h)";

        // 2. whatever is still inside the toy body (or closer than the margin) goes out along the toy surface normal;
        // only faces turned outwards: pushing the inside of a hat or a collar out as well put it in front of the outside
        // (dark inside faces showing)
        var dir = new Vector3[n];
        var need = new float[n];
        var srcNormals = mesh.normals;
        var itemNormal = new Vector3[n];
        bool haveNormals = srcNormals.Length == verts.Length;
        for (int g = 0; g < n; g++)
        {
            if (!ok[g]) continue;
            if (haveNormals) itemNormal[g] = M[g].MultiplyVector(srcNormals[groups[g]]).normalized;
            Vector3 p = pos[g] + move[g];
            int t = Nearest(data.toy, p, Refine * data.height);
            if (t >= 0)
            {
                Vector3 tn = data.toy.normals[t];
                float d = Vector3.Dot(p - data.toy.points[t], tn);
                bool outward = !haveNormals || Vector3.Dot(itemNormal[g], tn) > 0f;
                if (d < margin && outward) { dir[g] = tn; need[g] = margin - d; }
            }
        }
        // 3. toy vertices that poke out between the item's vertices push the nearest item vertex further out along the
        // item's own normal; only item faces turned the same way as the toy surface count (not the inside of a hat)
        if (haveNormals)
        {
            float lateralMax = 0.02f * h, reach = 0.03f * h;
            var moved = new Vector3[n];
            int firstOk = System.Array.IndexOf(ok, true);
            for (int pass = 0; pass < 2 && firstOk >= 0; pass++)
            {
                Vector3 lo = Vector3.one * float.MaxValue, hi = -lo;
                for (int g = 0; g < n; g++)
                {
                    moved[g] = ok[g] ? pos[g] + move[g] + dir[g] * need[g] : pos[firstOk] + move[firstOk];
                    if (ok[g]) { lo = Vector3.Min(lo, moved[g]); hi = Vector3.Max(hi, moved[g]); }
                }
                var itemBody = MakeBody(moved, itemNormal, 0f, 0f, 0.02f * h); // buckets only
                var extra = new float[n];
                var toyPts = data.toy.points; var toyNrm = data.toy.normals;
                lo -= Vector3.one * reach; hi += Vector3.one * reach;
                for (int t = 0; t < toyPts.Length; t++)
                {
                    Vector3 tp = toyPts[t];
                    if (tp.x < lo.x || tp.y < lo.y || tp.z < lo.z || tp.x > hi.x || tp.y > hi.y || tp.z > hi.z) continue;
                    int g = NearestInBuckets(itemBody, tp, reach);
                    if (g < 0 || !ok[g]) continue;
                    Vector3 inrm = itemNormal[g];
                    if (Vector3.Dot(inrm, toyNrm[t]) < 0.3f) continue;
                    Vector3 rel = tp - moved[g];
                    if (rel.sqrMagnitude > reach * reach) continue;
                    float d = Vector3.Dot(rel, inrm);
                    if (d <= -margin || (rel - inrm * d).sqrMagnitude > lateralMax * lateralMax) continue;
                    extra[g] = Mathf.Max(extra[g], d + margin);
                }
                bool changed = false;
                for (int g = 0; g < n; g++)
                {
                    if (extra[g] <= 0f) continue;
                    Vector3 total = dir[g] * need[g] + itemNormal[g] * extra[g];
                    need[g] = total.magnitude; dir[g] = need[g] > 0f ? total / need[g] : Vector3.zero;
                    changed = true;
                }
                if (!changed) break;
            }
        }
        // 4. a rigid head item grows evenly about the toy head's centre until it covers what still pokes through (a cap
        // over the toy's own cap): pushing its vertices one by one bent it
        var push = new Vector3[n];
        var growing = new List<float>();
        Vector3 c = data.headCentre;
        for (int g = 0; g < n; g++)
        {
            if (!ok[g] || !rigid[g] || need[g] <= 0f) continue;
            Vector3 radial = pos[g] - c;
            float r = radial.magnitude;
            if (r < 1e-6f) continue;
            float along = Mathf.Max(Vector3.Dot(radial / r, dir[g]), 0.3f);
            growing.Add((r + need[g] / along) / r);
        }
        float grow = 1f;
        if (growing.Count > 0)
        {
            growing.Sort();
            grow = Mathf.Clamp(growing[(int)((growing.Count - 1) * 0.6f)], 1f, 1.25f); // 60th percentile, at most +25 %: a few deep vertices (a rim near the neck) must not blow it up
        }
        var soft = new bool[n];
        for (int g = 0; g < n; g++)
        {
            if (!ok[g]) continue;
            if (rigid[g]) { push[g] = (pos[g] - c) * (grow - 1f); need[g] = 0f; }
            else { push[g] = dir[g] * need[g]; soft[g] = true; }
        }
        Smooth(push, soft, neighbours, dir, need, 6);

        int okCount = 0, pushed = 0; float maxMove = 0f, maxPush = 0f;
        for (int g = 0; g < n; g++)
        {
            if (!ok[g]) continue;
            okCount++;
            maxMove = Mathf.Max(maxMove, move[g].magnitude);
            if (need[g] > 0f) { pushed++; maxPush = Mathf.Max(maxPush, need[g]); }
        }
        LastReport = $"{mesh.name}: groups {n}, skinned {okCount}, max carry {maxMove / h:F3} h, pushed out {pushed} (max {maxPush / h:F3} h), head item grown x{grow:F2}{clampReport}";
        if (okCount == 0) return null;

        var outVerts = (Vector3[])verts.Clone();
        for (int i = 0; i < verts.Length; i++)
        {
            int g = groupOf[i];
            if (!ok[g]) continue;
            Vector3 delta = move[g] + push[g];
            if (delta.sqrMagnitude < 1e-14f) continue;
            outVerts[i] = M[g].inverse.MultiplyPoint3x4(pos[g] + delta);
        }
        var copy = Object.Instantiate(mesh);
        copy.name = mesh.name + "_toy";
        copy.vertices = outVerts;
        copy.RecalculateBounds();
        return copy;
    }

    /// <summary>Per item bone: is it the head or below it (in the item's own bone tree, by name)?</summary>
    static bool[] HeadBones(Transform[] bones, Dictionary<string, string> bindParents)
    {
        var result = new bool[bones.Length];
        for (int i = 0; i < bones.Length; i++)
        {
            if (bones[i] == null) continue;
            string name = bones[i].name;
            for (int guard = 0; guard < 24 && name != null; guard++)
            {
                if (name == "bip_head") { result[i] = true; break; }
                if (bindParents == null || !bindParents.TryGetValue(name, out name)) break;
            }
        }
        return result;
    }

    /// <summary>Averages each value with its neighbours' (half and half), several times. With dir / need: never less
    /// than need along dir afterwards.</summary>
    static void Smooth(Vector3[] values, bool[] ok, List<int>[] neighbours, Vector3[] dir, float[] need, int iterations)
    {
        int n = values.Length;
        var next = new Vector3[n];
        for (int it = 0; it < iterations; it++)
        {
            for (int g = 0; g < n; g++)
            {
                Vector3 v = values[g];
                if (!ok[g]) { next[g] = v; continue; }
                if (neighbours[g] != null)
                {
                    Vector3 sum = Vector3.zero; int c = 0;
                    foreach (int nb in neighbours[g]) if (ok[nb]) { sum += values[nb]; c++; }
                    if (c > 0) v = Vector3.Lerp(v, sum / c, 0.5f);
                }
                if (need != null && need[g] > 0f)
                {
                    float along = Vector3.Dot(v, dir[g]);
                    if (along < need[g]) v += dir[g] * (need[g] - along);
                }
                next[g] = v;
            }
            System.Array.Copy(next, values, n);
        }
    }
}
