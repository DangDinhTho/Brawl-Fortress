using System.Collections;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Short message that fades in near the bottom of the screen and goes away by itself (no tap needed).
/// Built at runtime on its own overlay canvas above every popup; one at a time (a new message replaces the old one).
/// Usage: Toast.Show("text", font) – font null = Unity's built-in font.
/// </summary>
public class Toast : MonoBehaviour
{
    public static float Duration = 1.8f;
    const float Fade = 0.2f;

    static Toast instance;

    Text text;
    CanvasGroup group;
    Coroutine running;

    public static void Show(string message, Font font = null)
    {
        if (string.IsNullOrEmpty(message)) return;
        if (instance == null) instance = Create();
        instance.ShowMessage(message, font);
    }

    static Toast Create()
    {
        var root = new GameObject("Toast", typeof(RectTransform));
        DontDestroyOnLoad(root);
        var canvas = root.AddComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        canvas.overrideSorting = true;
        canvas.sortingOrder = 32000;
        var scaler = root.AddComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1920, 1080);
        scaler.matchWidthOrHeight = 1f;

        // Panel: dark rounded box, bottom centre, sized to the text
        var box = BrawlHudKit.Box("Box", root.transform, 22, new Color(0.06f, 0.05f, 0.1f, 0.88f));
        var br = box.rectTransform;
        br.anchorMin = br.anchorMax = new Vector2(0.5f, 0.22f);
        br.pivot = new Vector2(0.5f, 0.5f);
        var fit = box.gameObject.AddComponent<ContentSizeFitter>();
        fit.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
        fit.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
        var layout = box.gameObject.AddComponent<HorizontalLayoutGroup>();
        layout.padding = new RectOffset(48, 48, 22, 22);
        layout.childAlignment = TextAnchor.MiddleCenter;
        layout.childControlWidth = layout.childControlHeight = true;
        layout.childForceExpandWidth = layout.childForceExpandHeight = false;

        var t = BrawlHudKit.Rect("Text", box.transform).gameObject.AddComponent<Text>();
        t.fontSize = 40;
        t.color = Color.white;
        t.alignment = TextAnchor.MiddleCenter;
        t.horizontalOverflow = HorizontalWrapMode.Overflow;
        t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        var outline = t.gameObject.AddComponent<Outline>();
        outline.effectColor = new Color(0f, 0f, 0f, 0.8f);
        outline.effectDistance = new Vector2(2f, -2f);

        var toast = root.AddComponent<Toast>();
        toast.text = t;
        toast.group = root.AddComponent<CanvasGroup>();
        toast.group.blocksRaycasts = false;
        toast.group.interactable = false;
        toast.group.alpha = 0f;
        return toast;
    }

    void ShowMessage(string message, Font font)
    {
        text.font = font != null ? font : Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
        text.text = message;
        if (running != null) StopCoroutine(running);
        running = StartCoroutine(Play());
    }

    IEnumerator Play()
    {
        // Unscaled time: works while a popup pauses the game
        for (float t = group.alpha * Fade; t < Fade; t += Time.unscaledDeltaTime)
        {
            group.alpha = t / Fade;
            yield return null;
        }
        group.alpha = 1f;
        yield return new WaitForSecondsRealtime(Duration);
        for (float t = 0f; t < Fade; t += Time.unscaledDeltaTime)
        {
            group.alpha = 1f - t / Fade;
            yield return null;
        }
        group.alpha = 0f;
        running = null;
    }
}
