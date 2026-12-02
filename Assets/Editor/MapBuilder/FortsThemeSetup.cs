using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

/// <summary>
/// Forts theme assets (run as part of Tools/Maps/Ice Theme/Setup Assets, same folder and palette as the other themes):
/// the FortFloor (a summer meadow, Tools/IceArt/forts_tex.py -> FortGround.png), the Creek prefab (a strip of water
/// along X with wobbly banks, BrawlFortress/Creek + Assets/Scripts/Map/CreekWater.cs: wading slows you) and the sky.
/// Props: Tools/IceArt/props22.py (red timber stockade vs blue concrete post).
/// </summary>
public static class FortsThemeSetup
{
    const string Root = IceThemeSetup.Root;
    const string PrefabDir = IceThemeSetup.PrefabDir;
    public const string GroundMat = Root + "/FortGround.mat";
    public const string CreekMat = Root + "/Creek.mat";
    public const string SkyMat = Root + "/FortsSky.mat";
    const string CreekMeshPath = Root + "/CreekMesh.asset";

    /// <summary>Creek: half its length (it runs under the canyon rocks at the sides) and half its width at the banks.</summary>
    public const float CreekHalfLength = 20f, CreekHalfWidth = 1.95f;

    /// <summary>After the prefabs exist. Returns how many prefabs it made.</summary>
    public static int Setup(Material reference)
    {
        int made = 0;
        if (AssetImporter.GetAtPath(Root + "/FortGround.png") is TextureImporter ti)
        {
            ti.textureType = TextureImporterType.Default; ti.wrapMode = TextureWrapMode.Repeat; ti.mipmapEnabled = true;
            ti.filterMode = FilterMode.Bilinear; ti.anisoLevel = 4; ti.textureCompression = TextureImporterCompression.Compressed; ti.sRGBTexture = true;
            ti.SaveAndReimport();
        }
        var gtex = AssetDatabase.LoadAssetAtPath<Texture2D>(Root + "/FortGround.png");
        if (gtex != null)
        {   // the soft Greek daylight the Forts maps use
            var g = IceThemeSetup.MakeMat(GroundMat, reference, gtex, Color.white);
            if (g.HasProperty("_Color")) g.SetColor("_Color", new Color(0.98f, 0.98f, 0.96f));
            if (g.HasProperty("_ColorDim")) g.SetColor("_ColorDim", new Color(0.72f, 0.74f, 0.70f));
            EditorUtility.SetDirty(g);
            if (IceThemeSetup.MakeFloor(g, "FortFloor")) made++;
        }
        var creekSh = Shader.Find("BrawlFortress/Creek");
        if (creekSh != null)
        {
            var cm = IceThemeSetup.Save(CreekMat, new Material(creekSh));
            var go = new GameObject("Creek");
            var cw = go.AddComponent<CreekWater>();
            cw.halfLength = CreekHalfLength; cw.halfWidth = CreekHalfWidth - 0.25f;
            var w = new GameObject("Water");
            w.AddComponent<MeshFilter>().sharedMesh = StripMesh();
            var r = w.AddComponent<MeshRenderer>(); r.sharedMaterial = cm;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            w.transform.SetParent(go.transform, false); w.transform.localPosition = new Vector3(0f, 0.03f, 0f);
            PrefabUtility.SaveAsPrefabAsset(go, PrefabDir + "/Creek.prefab");
            Object.DestroyImmediate(go); made++;
        }
        else Debug.LogWarning("[Forts] the BrawlFortress/Creek shader is missing");
        var skySh = Shader.Find("BrawlFortress/SkyGradient");
        if (skySh != null)
        {   // a clear summer sky: blue above, a pale haze at the horizon
            var sky = new Material(skySh);
            sky.SetColor("_Top", new Color(0.32f, 0.58f, 0.92f)); sky.SetColor("_Horizon", new Color(0.86f, 0.92f, 0.94f));
            sky.SetColor("_Bottom", new Color(0.70f, 0.78f, 0.66f)); sky.SetFloat("_Exponent", 0.7f);
            IceThemeSetup.Save(SkyMat, sky);
        }
        return made;
    }

    /// <summary>A flat strip along X (CreekHalfLength each way) whose two banks wobble: vertex alpha 1 down the middle,
    /// 0 on the banks (the Creek shader draws the depth, the foam and the wet bank from it). The two banks are point
    /// symmetric (a bulge on one side faces the same bulge on the other after the map's point mirror). Written into the
    /// existing asset with the Mesh API.</summary>
    static Mesh StripMesh()
    {
        var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(CreekMeshPath);
        if (mesh == null) { mesh = new Mesh { name = "Creek" }; AssetDatabase.CreateAsset(mesh, CreekMeshPath); }
        mesh.Clear();
        float step = 0.4f; int nx = Mathf.RoundToInt(CreekHalfLength * 2f / step) + 1;
        float[] across = { -1f, -0.94f, -0.82f, -0.6f, -0.3f, 0f, 0.3f, 0.6f, 0.82f, 0.94f, 1f };
        float[] alpha = { 0f, 0.12f, 0.3f, 0.6f, 0.9f, 1f, 0.9f, 0.6f, 0.3f, 0.12f, 0f };
        int na = across.Length;
        var verts = new List<Vector3>(); var cols = new List<Color>(); var tris = new List<int>();
        for (int i = 0; i < nx; i++)
        {
            float x = -CreekHalfLength + i * step;
            for (int j = 0; j < na; j++)
            {
                float s = across[j];
                // bank wobble: side +1 at x uses the same shape as side -1 at -x (point symmetry)
                float xs = s >= 0f ? x : -x;
                float wob = 1f + 0.08f * Mathf.Sin(xs * 0.55f + 1.3f) + 0.05f * Mathf.Sin(xs * 1.7f + 0.4f) + 0.03f * Mathf.Sin(xs * 3.9f + 2.0f);
                verts.Add(new Vector3(x, 0f, s * CreekHalfWidth * (Mathf.Abs(s) > 0.5f ? wob : 1f)));
                cols.Add(new Color(1, 1, 1, alpha[j]));
            }
        }
        for (int i = 0; i < nx - 1; i++)
            for (int j = 0; j < na - 1; j++)
            {
                int a = i * na + j, b = a + 1, c = a + na, d = c + 1;
                tris.AddRange(new[] { a, b, d, a, d, c });
            }
        mesh.SetVertices(verts); mesh.SetColors(cols); mesh.SetTriangles(tris, 0);
        mesh.RecalculateNormals(); mesh.RecalculateBounds();
        if (mesh.normals.Length > 0 && mesh.normals[0].y < 0f) { tris.Reverse(); mesh.SetTriangles(tris, 0); mesh.RecalculateNormals(); }
        EditorUtility.SetDirty(mesh);
        return mesh;
    }
}
