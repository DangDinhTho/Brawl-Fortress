using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Event IAP offer (EventPack): the event's artwork (Resources/Events, picked from the event id) as the whole popup,
/// and on its open right half the event name, the time left, the pack's rewards, a "-50%" tag, the price before the
/// discount (red, struck out: pack price / (1 - discount)) and the buy button with the store price.
/// Opened by HomeManager when the game opens and every `event_pack_every_matches` returns from a match.
/// The prefab (Tools/UI/Setup Event Pack Popup) is PopupMapInfo's: Panel + CloseBtn; the content is built here at
/// runtime with BrawlHudKit (Lilita One, thick outline), like PopupMapInfo.
/// </summary>
public class PopupEventPack : PopupBase
{
    public RectTransform panel;
    public Button closeBtn;
    [Tooltip("Font of the texts (Lilita One)")] public TMP_FontAsset font;
    [Tooltip("Buy button (GUI PRO Kit Btn_MainButton_Green)")] public Sprite buyButtonSprite;
    [Tooltip("Ribbon behind the event name (GUI PRO Kit Label_TitleRibbon_Yellow)")] public Sprite ribbonSprite;
    [Tooltip("Panel size at a 720 px high canvas (the art is 2752 x 1536)")] public Vector2 panelSize = new Vector2(1160f, 647f);
    [Tooltip("Gap kept to the left / right of the safe area when the screen is too narrow for the panel")] public float sideGap = 24f;

    Image art;
    TextMeshProUGUI title, timeText, oldPrice, priceText, discountText;
    RectTransform rewardGrid, discountTag;
    Button buyBtn;
    bool built;
    EventPack.EventInfo ev;
    ItemConfig pack;
    float nextTick;

    static readonly Color Yellow = new Color(1f, 0.86f, 0.3f);
    static readonly Color Navy = new Color(0.07f, 0.1f, 0.22f, 0.78f);
    static readonly Color CardColor = new Color(0.16f, 0.22f, 0.42f);
    static readonly Color Red = new Color(0.93f, 0.16f, 0.14f);

    void Awake()
    {
        if (closeBtn) closeBtn.onClick.AddListener(Dismiss);
        Build();
    }

    void OnEnable() { GameManager.OnInventoryUpdated += OnInventory; }
    void OnDisable() { GameManager.OnInventoryUpdated -= OnInventory; }

    public override void OnCreate(params object[] args)
    {
        base.OnCreate(args);
        Build();
        ev = EventPack.Current;
        pack = EventPack.Offer();
        if (ev == null || pack == null) { Dismiss(); return; }
        Fit();
        Fill();
    }

    // bought (here or elsewhere) -> nothing left to offer
    void OnInventory()
    {
        if (this != null && gameObject.activeInHierarchy && EventPack.Offer() == null) Dismiss();
    }

    void Update()
    {
        if (ev == null || Time.unscaledTime < nextTick) return;
        nextTick = Time.unscaledTime + 0.25f;
        var left = ev.Remaining;
        if (left <= TimeSpan.Zero) { Dismiss(); return; }
        timeText.text = LocalizationManager.Localize("event_pack_ends") + " " + FormatTime(left);
        RefreshPrices(); // the store prices may arrive after the popup opened
    }

    // ------------------------------------------------------------------ layout

    TextMeshProUGUI Label(string name, Transform parent, float size, Color color, TextAlignmentOptions align, float outline = 0.28f)
    {
        var t = BrawlHudKit.Text(name, parent, font, size, color, outline);
        t.alignment = align;
        t.enableWordWrapping = false;
        return t;
    }

    static void Place(RectTransform r, Vector2 center, Vector2 size)
    {
        r.anchorMin = r.anchorMax = new Vector2(0.5f, 0.5f);
        r.pivot = new Vector2(0.5f, 0.5f);
        r.sizeDelta = size;
        r.anchoredPosition = center;
    }

    void Build()
    {
        if (built || panel == null) return;
        built = true;
        if (font == null) { var s = OverheadBarStyle.Get(); if (s != null) font = s.font; }

        // the artwork is the popup: a rounded mask over it, a dark rim and a drop shadow
        var panelImage = panel.GetComponent<Image>();
        if (panelImage) panelImage.enabled = false;
        // centred on the screen, not moved by SafeAreaInset (Fit shrinks it to stay clear of a notch on both sides)
        if (panel.GetComponent<SafeAreaIgnore>() == null) panel.gameObject.AddComponent<SafeAreaIgnore>();
        var shadow = BrawlHudKit.Box("Shadow", panel, 34, new Color(0f, 0f, 0f, 0.5f)).rectTransform;
        BrawlHudKit.Stretch(shadow, -6f, -16f, -6f, 4f);
        BrawlHudKit.Stretch(BrawlHudKit.Box("Rim", panel, 34, BrawlHudKit.OutlineColor).rectTransform, -6f);
        var maskImg = BrawlHudKit.Box("Mask", panel, 28, Color.white);
        BrawlHudKit.Stretch(maskImg.rectTransform, 0f);
        maskImg.gameObject.AddComponent<Mask>().showMaskGraphic = false;
        art = BrawlHudKit.Plain("Art", maskImg.rectTransform, Color.white);
        BrawlHudKit.Stretch(art.rectTransform, 0f);
        art.preserveAspect = false;
        art.raycastTarget = true; // taps on the art do not fall through to Home

        // right half (the art leaves it open): x 40..560 from the centre
        const float colX = 300f, colW = 520f;

        // event name on a ribbon
        var ribbon = BrawlHudKit.Rect("Ribbon", panel);
        Place(ribbon, new Vector2(colX, 238f), new Vector2(colW + 60f, 104f));
        if (ribbonSprite != null)
        {
            var ri = ribbon.gameObject.AddComponent<Image>();
            ri.sprite = ribbonSprite; ri.type = Image.Type.Sliced; ri.raycastTarget = false;
        }
        title = Label("Title", ribbon, 50f, Color.white, TextAlignmentOptions.Center, 0.32f);
        // the ribbon's front band is its upper 85 % (the folded tails hang below): text centred on the band
        BrawlHudKit.Stretch(title.rectTransform, 70f, 30f, 70f, 4f);
        title.enableAutoSizing = true; title.fontSizeMin = 26f; title.fontSizeMax = 50f;

        // time left
        var timeBox = BrawlHudKit.Box("TimeLeft", panel, 22, Navy);
        Place(timeBox.rectTransform, new Vector2(colX, 158f), new Vector2(400f, 50f));
        timeText = Label("Text", timeBox.rectTransform, 28f, Yellow, TextAlignmentOptions.Center, 0.26f);
        BrawlHudKit.Stretch(timeText.rectTransform, 10f, 0f, 10f, 0f);

        // rewards
        var rewards = BrawlHudKit.Box("Rewards", panel, 26, Navy);
        Place(rewards.rectTransform, new Vector2(colX, 6f), new Vector2(colW, 236f));
        rewardGrid = BrawlHudKit.Rect("Grid", rewards.rectTransform);
        BrawlHudKit.Stretch(rewardGrid, 12f);
        var grid = rewardGrid.gameObject.AddComponent<GridLayoutGroup>();
        grid.cellSize = new Vector2(114f, 100f);
        grid.spacing = new Vector2(10f, 10f);
        grid.childAlignment = TextAnchor.MiddleCenter;
        grid.constraint = GridLayoutGroup.Constraint.FixedColumnCount;
        grid.constraintCount = 4;

        // price before the discount (red, struck out) over the buy button
        var oldBox = BrawlHudKit.Box("OldPriceBack", panel, 20, Navy);
        Place(oldBox.rectTransform, new Vector2(colX + 70f, -152f), new Vector2(210f, 44f));
        oldPrice = Label("OldPrice", oldBox.rectTransform, 34f, new Color(1f, 0.3f, 0.26f), TextAlignmentOptions.Center, 0.3f);
        BrawlHudKit.Stretch(oldPrice.rectTransform, 8f, 0f, 8f, 0f);
        oldPrice.enableAutoSizing = true; oldPrice.fontSizeMin = 20f; oldPrice.fontSizeMax = 34f;

        var buy = BrawlHudKit.Rect("BuyBtn", panel);
        Place(buy, new Vector2(colX + 70f, -222f), new Vector2(300f, 92f));
        var buyImg = buy.gameObject.AddComponent<Image>();
        if (buyButtonSprite != null)
        {
            // 4-side sliced copy of the kit button (Assets/UI/EventPack): the kit one is sliced left / right only and its
            // round corners were squashed at 92 px; x1.55 = drawn like the 145 px kit art scaled to this height
            buyImg.sprite = buyButtonSprite; buyImg.type = Image.Type.Sliced; buyImg.pixelsPerUnitMultiplier = 1.55f;
        }
        else buyImg.color = new Color(0.3f, 0.78f, 0.2f);
        buyBtn = buy.gameObject.AddComponent<Button>();
        buyBtn.targetGraphic = buyImg;
        buyBtn.onClick.AddListener(() => UIPackItem.Buy(pack));
        priceText = Label("Price", buy, 44f, Color.white, TextAlignmentOptions.Center, 0.32f);
        BrawlHudKit.Stretch(priceText.rectTransform, 16f, 12f, 16f, 6f);
        priceText.enableAutoSizing = true; priceText.fontSizeMin = 24f; priceText.fontSizeMax = 44f;

        // "-50%" tag, tilted, left of the price
        discountTag = BrawlHudKit.Rect("DiscountTag", panel);
        Place(discountTag, new Vector2(colX - 170f, -190f), new Vector2(150f, 84f));
        discountTag.localRotation = Quaternion.Euler(0f, 0f, 10f);
        var tagRim = BrawlHudKit.Box("Rim", discountTag, 20, BrawlHudKit.OutlineColor);
        BrawlHudKit.Stretch(tagRim.rectTransform, 0f);
        var tagFill = BrawlHudKit.Box("Fill", discountTag, 16, Red);
        BrawlHudKit.Stretch(tagFill.rectTransform, 5f);
        discountText = Label("Text", discountTag, 44f, Yellow, TextAlignmentOptions.Center, 0.32f);
        BrawlHudKit.Stretch(discountText.rectTransform, 6f, 4f, 6f, 0f);

        if (closeBtn != null) closeBtn.transform.SetAsLastSibling();
    }

    /// <summary>The panel keeps the art's shape and shrinks to fit inside the safe area on narrow screens (4:3).</summary>
    void Fit()
    {
        panel.sizeDelta = panelSize;
        var parent = panel.parent as RectTransform;
        float scale = 1f;
        if (parent != null && parent.rect.width > 1f)
        {
            // the panel stays centred: keep it clear of a notch on either side (the safe area's widest inset, both sides)
            float safeFrac = 1f;
            var sa = Screen.safeArea;
            if (Screen.width > 0 && sa.width > 0f && sa.xMax <= Screen.width + 1 && sa.yMax <= Screen.height + 1) // the editor can report another device's area
            {
                float inset = Mathf.Max(sa.xMin, Screen.width - sa.xMax);
                safeFrac = (Screen.width - 2f * inset) / Screen.width;
            }
            float usable = parent.rect.width * safeFrac - 2f * sideGap;
            scale = Mathf.Min(1f, usable / panelSize.x, (parent.rect.height - 2f * 12f) / panelSize.y);
        }
        panel.localScale = Vector3.one * Mathf.Max(0.5f, scale);
        panel.anchoredPosition = Vector2.zero;
    }

    // ------------------------------------------------------------------ data

    void Fill()
    {
        art.sprite = EventPack.Art(ev);
        art.color = art.sprite != null ? Color.white : new Color(0.12f, 0.18f, 0.38f);
        string name = LocalizationManager.Localize(ev.name); // a Main.csv key, or the text itself
        title.text = name;
        discountText.text = "-" + Mathf.RoundToInt(ev.discount) + "%";
        timeText.text = LocalizationManager.Localize("event_pack_ends") + " " + FormatTime(ev.Remaining);

        for (int i = rewardGrid.childCount - 1; i >= 0; i--) Destroy(rewardGrid.GetChild(i).gameObject);
        var data = pack.itemProperties.packData;
        int count = 0;
        if (data.currncies != null)
            foreach (var c in data.currncies)
            {
                if (count++ >= 8) break;
                AddReward(GUIManager.instan.iconAtlas.GetSprite(c.currency.ToString()), c.quantity);
            }
        if (data.itemDatas != null)
            foreach (var it in data.itemDatas)
            {
                if (count++ >= 8) break;
                AddReward(GUIManager.instan.GetItemIcon(it.itemId), it.quantity);
            }
        RefreshPrices();
        nextTick = 0f;
    }

    void AddReward(Sprite icon, int quantity)
    {
        var card = BrawlHudKit.Box("Reward", rewardGrid, 16, BrawlHudKit.OutlineColor);
        var fill = BrawlHudKit.Box("Fill", card.rectTransform, 12, CardColor);
        BrawlHudKit.Stretch(fill.rectTransform, 4f);
        var img = BrawlHudKit.Plain("Icon", card.rectTransform, Color.white);
        BrawlHudKit.Stretch(img.rectTransform, 12f, 18f, 12f, 8f);
        img.sprite = icon;
        img.preserveAspect = true;
        img.enabled = icon != null;
        var q = Label("Qty", card.rectTransform, 30f, Color.white, TextAlignmentOptions.BottomRight, 0.3f);
        BrawlHudKit.Stretch(q.rectTransform, 6f, 2f, 10f, 0f);
        q.text = "x" + quantity;
    }

    void RefreshPrices()
    {
        if (pack == null) return;
        priceText.text = UIPackItem.PriceText(pack);
        float full = 100f / Mathf.Max(1f, 100f - ev.discount); // 50% off -> the full price is x2
        string before = UIPackItem.PriceTextScaled(pack, full);
        oldPrice.text = string.IsNullOrEmpty(before) ? "" : "<s>" + before + "</s>";
    }

    static string FormatTime(TimeSpan t)
    {
        if (t < TimeSpan.Zero) t = TimeSpan.Zero;
        return t.Days > 0
            ? $"{t.Days}d {t.Hours:00}:{t.Minutes:00}:{t.Seconds:00}"
            : $"{t.Hours:00}:{t.Minutes:00}:{t.Seconds:00}";
    }
}
