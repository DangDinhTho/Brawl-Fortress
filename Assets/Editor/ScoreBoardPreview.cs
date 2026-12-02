using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

/// <summary>Editor-only render of PopupScoreBoard filled with sample rows (no Play mode, no scene change): for checking
/// the look after Tools/UI/Restyle Score Board. ScoreBoardPreview.Render(path, scale, crop).</summary>
public static class ScoreBoardPreview
{
    public static void Render(string path, int scale = 1, RectInt crop = default)
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Resources/Popups/PopupScoreBoard.prefab");
        int W = 1920 * scale, H = 1080 * scale;
        var camGo = new GameObject("tmpCam") { hideFlags = HideFlags.HideAndDontSave };
        var cam = camGo.AddComponent<Camera>();
        cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(0.35f, 0.45f, 0.35f);
        cam.orthographic = true; cam.transform.position = new Vector3(5000, 5000, -10); cam.cullingMask = 1 << 5;
        var cGo = new GameObject("tmpCanvas") { hideFlags = HideFlags.HideAndDontSave, layer = 5 };
        var canvas = cGo.AddComponent<Canvas>(); canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = cam; canvas.planeDistance = 5;
        var sc = cGo.AddComponent<CanvasScaler>(); sc.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        sc.referenceResolution = new Vector2(1920, 1080); sc.matchWidthOrHeight = 1;
        var inst = (GameObject)Object.Instantiate(prefab, cGo.transform, false); inst.hideFlags = HideFlags.HideAndDontSave;
        var rt = new RenderTexture(W, H, 24); cam.targetTexture = rt;
        try
        {
            var tmpl = inst.transform.Find("Board/ScrollViewRed/Viewport/Content/PlayerScoreItem").GetComponent<UIPlayerScoreItem>();
            var contents = new[] { inst.transform.Find("Board/ScrollViewRed/Viewport/Content"), inst.transform.Find("Board/ScrollViewBlue/Viewport/Content") };
            string[] cls = { "soldier", "demoman", "heavy", "medic", "pyro", "scout", "sniper", "spy", "engineer" };
            string[] names = { "Tho", "BotHeavy", "xX_Sniper_Xx", "Medic Bot", "PyroManiac", "Scouty" };
            tmpl.gameObject.SetActive(false);
            for (int t = 0; t < 2; t++)
                for (int i = 0; i < 6; i++)
                {
                    var it = Object.Instantiate(tmpl.gameObject, contents[t]).GetComponent<UIPlayerScoreItem>();
                    it.gameObject.SetActive(true);
                    it.SetColor(t == 0 ? Team.red : Team.blue);
                    it.txtPlayerName.text = names[(i + t) % names.Length];
                    it.txtKill.text = (7 - i).ToString(); it.txtDeath.text = (i + 1).ToString(); it.txtDamage.text = (1450 - i * 230).ToString();
                    it.classIcon.sprite = AssetDatabase.LoadAssetAtPath<Sprite>("Assets/GUIComplete/class_icons/class_emblem_" + cls[(i * 2 + t) % 9] + "_" + (t == 0 ? "red" : "blue") + ".png");
                    if (it.classIconShadow != null) it.classIconShadow.sprite = it.classIcon.sprite;
                }
            var ps = inst.GetComponent<PopupScoreBoard>();
            ps.txtTeamScores[0].text = "12"; ps.txtTeamScores[1].text = "9";
            ps.txtPlayerCounts[0].text = "6 players"; ps.txtPlayerCounts[1].text = "6 players";
            inst.transform.Find("GoHomeBtn").gameObject.SetActive(true);
            foreach (var t in inst.GetComponentsInChildren<Transform>(true)) t.gameObject.layer = 5;
            foreach (var mb in inst.GetComponentsInChildren<MonoBehaviour>(true))
                if (!(mb is Graphic) && !(mb is LayoutGroup) && !(mb is ContentSizeFitter) && !(mb is Mask) && !(mb is RectMask2D) && !(mb is LayoutElement)) mb.enabled = false;
            for (int k = 0; k < 3; k++)
            {
                Canvas.ForceUpdateCanvases();
                foreach (var r in inst.GetComponentsInChildren<RectTransform>()) LayoutRebuilder.ForceRebuildLayoutImmediate(r);
                cam.Render();
            }
            if (crop.width <= 0) crop = new RectInt(0, 0, W, H);
            RenderTexture.active = rt;
            var tex = new Texture2D(crop.width, crop.height, TextureFormat.RGB24, false);
            tex.ReadPixels(new Rect(crop.x, crop.y, crop.width, crop.height), 0, 0); tex.Apply();
            RenderTexture.active = null;
            System.IO.File.WriteAllBytes(path, tex.EncodeToPNG());
            Object.DestroyImmediate(tex);
        }
        finally
        {
            cam.targetTexture = null; Object.DestroyImmediate(rt);
            Object.DestroyImmediate(inst); Object.DestroyImmediate(cGo); Object.DestroyImmediate(camGo);
        }
    }
}
