using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// Tools/UI/Setup Ticket Popups (re-runnable): builds in the prefabs
///  - PopupTicketNotEnough: the IAP pack banner under the frame (UIPackBanner) and "xN" on the ticket icon;
///  - PopupConfirm: the "xN" badge on its icon (TicketPrice.Confirm: "use x tickets to play?").
/// Old pieces made by this menu are removed first.
/// </summary>
public static class TicketPopupSetup
{
    const string TicketPopup = "Assets/Resources/Popups/PopupTicketNotEnough.prefab";
    const string ConfirmPopup = "Assets/Resources/Popups/PopupConfirm.prefab";
    const string StorePopup = "Assets/Resources/Popups/PopupStore.prefab";
    const string FontPath = "Assets/GUI PRO Kit - Casual Game/ResourcesData/Fonts/LilitaOne-Regular Outline 40 SDF.asset";

    const float BannerW = 680f, BannerH = 170f, IconSize = 64f, IconGap = 6f, Pad = 22f;

    [MenuItem("Tools/UI/Setup Ticket Popups")]
    public static void Setup()
    {
        if (!Application.dataPath.Contains("Brawl Fortress")) return;
        var font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(FontPath);
        SetupTicketPopup(font);
        SetupConfirm(font);
        AssetDatabase.SaveAssets();
        Debug.Log("[TicketPopupSetup] done");
    }

    static void SetupTicketPopup(TMP_FontAsset font)
    {
        var store = AssetDatabase.LoadAssetAtPath<GameObject>(StorePopup);
        var storePack = store.GetComponentInChildren<UIPackItem>(true);
        var storeElement = storePack.GetComponentInChildren<UIPackElementItem>(true);

        var root = PrefabUtility.LoadPrefabContents(TicketPopup);
        try
        {
            var popup = root.GetComponent<PopupTicketNotEnough>();
            var panel = (RectTransform)root.transform.Find("Panel");
            Remove(root.transform, "PackBanner");
            var icon = panel.Find("Icon").GetComponent<Image>();
            Remove(icon.transform, "TicketNeed");

            // "x3" on the ticket icon, bottom-right like the map cards' ticket badge
            var need = Text("TicketNeed", icon.transform, font, 40, TextAlignmentOptions.BottomRight);
            Place(need.rectTransform, new Vector2(1, 0), new Vector2(1, 0), new Vector2(18, -6), new Vector2(110, 50));
            need.text = "x3";

            // banner under the frame (the frame moves up by panelShiftY while it shows)
            var banner = new GameObject("PackBanner", typeof(RectTransform), typeof(Image)).GetComponent<RectTransform>();
            banner.SetParent(root.transform, false);
            banner.SetSiblingIndex(panel.GetSiblingIndex() + 1);
            float panelBottom = panel.anchoredPosition.y + popup.panelShiftY - panel.sizeDelta.y * 0.5f;
            Place(banner, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0, panelBottom - 14f - BannerH * 0.5f), new Vector2(BannerW, BannerH));
            var bg = banner.GetComponent<Image>();
            var storeBg = storePack.GetComponent<Image>();
            bg.sprite = storeBg.sprite; bg.type = storeBg.type; bg.pixelsPerUnitMultiplier = storeBg.pixelsPerUnitMultiplier;

            var name = Text("Name", banner, font, 30, TextAlignmentOptions.Left);
            Place(name.rectTransform, new Vector2(0, 1), new Vector2(0, 1), new Vector2(Pad, -14), new Vector2(420, 40), new Vector2(0, 1));
            name.text = "Gold Pack";

            var items = new GameObject("Items", typeof(RectTransform), typeof(HorizontalLayoutGroup)).GetComponent<RectTransform>();
            items.SetParent(banner, false);
            float rowW = 6 * IconSize + 5 * IconGap;
            Place(items, new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(Pad, -20), new Vector2(rowW, IconSize), new Vector2(0, 0.5f));
            var hl = items.GetComponent<HorizontalLayoutGroup>();
            hl.spacing = IconGap; hl.childAlignment = TextAnchor.MiddleLeft;
            hl.childControlWidth = hl.childControlHeight = false;
            hl.childForceExpandWidth = hl.childForceExpandHeight = false;
            var element = Object.Instantiate(storeElement.gameObject, items, false);
            element.name = "Item";
            ((RectTransform)element.transform).sizeDelta = new Vector2(IconSize, IconSize);
            var qty = element.GetComponent<UIPackElementItem>().txtQuantity;
            if (qty) qty.fontSize = 17;

            var more = Text("More", banner, font, 30, TextAlignmentOptions.Left);
            Place(more.rectTransform, new Vector2(0, 0.5f), new Vector2(0, 0.5f), new Vector2(Pad + rowW + 8, -20), new Vector2(60, IconSize), new Vector2(0, 0.5f));
            more.text = "+2";

            var btn = new GameObject("BuyBtn", typeof(RectTransform), typeof(Image), typeof(Button)).GetComponent<RectTransform>();
            btn.SetParent(banner, false);
            Place(btn, new Vector2(1, 0.5f), new Vector2(1, 0.5f), new Vector2(-Pad, -6), new Vector2(170, 66), new Vector2(1, 0.5f));
            var storePrice = storePack.txtPrice.transform.parent.GetComponent<Image>();
            var btnImg = btn.GetComponent<Image>();
            btnImg.sprite = storePrice.sprite; btnImg.type = storePrice.type; btnImg.pixelsPerUnitMultiplier = storePrice.pixelsPerUnitMultiplier;
            btn.GetComponent<Button>().targetGraphic = btnImg;
            var price = Text("Price", btn, font, 30, TextAlignmentOptions.Center);
            Place(price.rectTransform, Vector2.zero, Vector2.one, new Vector2(0, 2), new Vector2(-12, 0));
            price.text = "$4.99";

            var ui = banner.gameObject.AddComponent<UIPackBanner>();
            ui.txtPackName = name; ui.itemContainer = items; ui.txtPrice = price;
            ui.buyBtn = btn.GetComponent<Button>(); ui.txtMore = more; ui.maxElements = 6;
            banner.gameObject.SetActive(false);

            popup.packBanner = ui;
            popup.panel = panel;
            popup.ticketIcon = icon;
            popup.txtTicketNeed = need;
            PrefabUtility.SaveAsPrefabAsset(root, TicketPopup);
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
    }

    static void SetupConfirm(TMP_FontAsset font)
    {
        var root = PrefabUtility.LoadPrefabContents(ConfirmPopup);
        try
        {
            var popup = root.GetComponent<PopupConfirm>();
            Remove(popup.icon.transform, "IconBadge");
            var badge = Text("IconBadge", popup.icon.transform, font, 36, TextAlignmentOptions.BottomRight);
            Place(badge.rectTransform, new Vector2(1, 0), new Vector2(1, 0), new Vector2(22, -8), new Vector2(110, 46));
            badge.text = "x3";
            badge.gameObject.SetActive(false);
            popup.txtIconBadge = badge;
            PrefabUtility.SaveAsPrefabAsset(root, ConfirmPopup);
        }
        finally { PrefabUtility.UnloadPrefabContents(root); }
    }

    static void Remove(Transform parent, string child)
    {
        var t = parent.Find(child);
        if (t) Object.DestroyImmediate(t.gameObject);
    }

    static TextMeshProUGUI Text(string name, Transform parent, TMP_FontAsset font, float size, TextAlignmentOptions align)
    {
        var t = new GameObject(name, typeof(RectTransform), typeof(TextMeshProUGUI)).GetComponent<TextMeshProUGUI>();
        t.transform.SetParent(parent, false);
        t.font = font;
        t.fontSize = size;
        t.alignment = align;
        t.color = Color.white;
        t.raycastTarget = false;
        t.enableWordWrapping = false;
        t.overflowMode = TextOverflowModes.Overflow;
        return t;
    }

    static void Place(RectTransform rt, Vector2 aMin, Vector2 aMax, Vector2 pos, Vector2 size, Vector2? pivot = null)
    {
        rt.anchorMin = aMin; rt.anchorMax = aMax;
        rt.pivot = pivot ?? (aMin == aMax ? aMin : new Vector2(0.5f, 0.5f));
        rt.anchoredPosition = pos; rt.sizeDelta = size;
    }
}
