using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// One card of the Engineer build popup (Card_UIBuilderItem: frame + name, this object = the icon).
/// Not built: a BUILD button under the icon (greyed with the whole card when the metal is short).
/// Built: green card frame, the building's own icon, and in place of the button its health bar
/// (or the build progress while it is being built / upgraded). The button and the bar are made at runtime.
/// </summary>
public class UIBuilderItem : MonoBehaviour
{
    [HideInInspector]
    public BuildableEntry entry;
    public BuildableType buildableType;
    //public Transform direcUI;
    public PopupEngineerBuilder popupEngineerBuilder;
    public Text txtStatus;
    [Tooltip("Old blueprint picture shown over the icon when built: no longer used, the icon stays")]
    public GameObject buildedObj;

    [Header("Look")]
    public Sprite buttonSprite;          // Btn_MainButton_Yellow
    public Sprite frameBuilt;            // Frame_CardFrame03_Green
    public Sprite metalIcon;             // Icon_GearWheels (as the metal count on the Engineer HUD)
    [Tooltip("Centre of the light bottom band of the card frame (card units)")]
    public float bandCenterY = -66f;
    public Vector2 buttonSize = new Vector2(140f, 37f);
    public Vector2 barSize = new Vector2(148f, 34f);
    public float priceY = -46f, buttonY = -78f;
    public static Color HealthColor = new Color(0.36f, 0.9f, 0.25f);
    public static Color ProgressColor = new Color(1f, 0.72f, 0.18f);

    Image cardFrame;
    Sprite frameNormal;
    Button buildButton;
    RectTransform bar;
    RectTransform barFill;
    Image barFillImage;
    Text txtBar;
    RectTransform price;
    Text txtPrice;
    bool uiReady;

    Transform Card => transform.parent != null && transform.parent.name.StartsWith("Card_") ? transform.parent : transform;

    void EnsureUI()
    {
        if (uiReady) return;
        uiReady = true;
        var card = Card;
        cardFrame = card != transform ? card.GetComponent<Image>() : null;
        if (cardFrame != null) frameNormal = cardFrame.sprite;
        if (buildedObj != null) buildedObj.SetActive(false);

        // BUILD button
        var btnRt = BrawlHudKit.Rect("BuildButton", card);
        btnRt.anchoredPosition = new Vector2(0f, buttonY);
        btnRt.sizeDelta = buttonSize;
        var btnImg = btnRt.gameObject.AddComponent<Image>();
        if (buttonSprite != null)
        {
            btnImg.sprite = buttonSprite; btnImg.type = Image.Type.Sliced;
            // The sprite is sliced left / right only: scale the whole sprite to the button height so the rounded
            // ends keep their shape (at multiplier 1 the 145 px tall ends were squashed into a 54 unit button)
            btnImg.pixelsPerUnitMultiplier = buttonSprite.rect.height / buttonSprite.pixelsPerUnit * 100f / buttonSize.y;
        }
        else { btnImg.sprite = BrawlHudKit.RoundRect(12); btnImg.type = Image.Type.Sliced; btnImg.color = ProgressColor; }
        buildButton = btnRt.gameObject.AddComponent<Button>();
        buildButton.targetGraphic = btnImg;
        buildButton.onClick.AddListener(OnSelectClick);
        if (txtStatus != null)
        {
            var tr = txtStatus.rectTransform;
            tr.SetParent(btnRt, false);
            BrawlHudKit.Stretch(tr, 4f, 5f, 4f, 1f);
            txtStatus.alignment = TextAnchor.MiddleCenter;
            txtStatus.raycastTarget = false;
            txtStatus.fontSize = 22;
        }

        // Metal price above the button: gear icon + cost
        price = BrawlHudKit.Rect("Price", card);
        price.anchoredPosition = new Vector2(0f, priceY);
        price.sizeDelta = new Vector2(buttonSize.x, 26f);
        var hl = price.gameObject.AddComponent<HorizontalLayoutGroup>();
        hl.childAlignment = TextAnchor.MiddleCenter; hl.spacing = 4f;
        hl.childControlWidth = hl.childControlHeight = true;
        hl.childForceExpandWidth = hl.childForceExpandHeight = false;
        if (metalIcon != null)
        {
            var ic = BrawlHudKit.Rect("Metal", price).gameObject.AddComponent<Image>();
            ic.sprite = metalIcon; ic.preserveAspect = true; ic.raycastTarget = false;
            var le = ic.gameObject.AddComponent<LayoutElement>();
            le.preferredWidth = le.preferredHeight = 26f;
        }
        txtPrice = BrawlHudKit.Rect("Cost", price).gameObject.AddComponent<Text>();
        txtPrice.font = txtStatus != null ? txtStatus.font : null;
        txtPrice.fontSize = 22; txtPrice.color = Color.white; txtPrice.raycastTarget = false;
        txtPrice.alignment = TextAnchor.MiddleLeft;
        txtPrice.horizontalOverflow = HorizontalWrapMode.Overflow;
        var pol = txtPrice.gameObject.AddComponent<Outline>();
        pol.effectColor = BrawlHudKit.OutlineColor; pol.effectDistance = new Vector2(2f, -2f);

        // Health / build progress bar (same place)
        var back = BrawlHudKit.Box("StatusBar", card, 10, BrawlHudKit.OutlineColor);
        bar = back.rectTransform;
        bar.anchoredPosition = new Vector2(0f, bandCenterY);
        bar.sizeDelta = barSize;
        var inner = BrawlHudKit.Box("Back", bar, 7, new Color(0.18f, 0.16f, 0.22f));
        BrawlHudKit.Stretch(inner.rectTransform, 4f);
        barFillImage = BrawlHudKit.Box("Fill", inner.rectTransform, 7, HealthColor);
        barFill = barFillImage.rectTransform;
        barFill.anchorMin = Vector2.zero; barFill.anchorMax = Vector2.one;
        barFill.offsetMin = barFill.offsetMax = Vector2.zero;
        var shine = BrawlHudKit.Box("Shine", barFill, 5, new Color(1f, 1f, 1f, 0.25f));
        shine.rectTransform.anchorMin = new Vector2(0f, 0.55f); shine.rectTransform.anchorMax = new Vector2(1f, 0.92f);
        shine.rectTransform.offsetMin = new Vector2(4f, 0f); shine.rectTransform.offsetMax = new Vector2(-4f, 0f);
        var txtRt = BrawlHudKit.Rect("Value", bar);
        BrawlHudKit.Stretch(txtRt, 0f);
        txtBar = txtRt.gameObject.AddComponent<Text>();
        txtBar.font = txtStatus != null ? txtStatus.font : null;
        txtBar.fontSize = 22;
        txtBar.alignment = TextAnchor.MiddleCenter;
        txtBar.color = Color.white;
        txtBar.raycastTarget = false;
        txtBar.horizontalOverflow = HorizontalWrapMode.Overflow;
        var ol = txtRt.gameObject.AddComponent<Outline>();
        ol.effectColor = BrawlHudKit.OutlineColor;
        ol.effectDistance = new Vector2(2f, -2f);
        bar.gameObject.SetActive(false);
    }

    public void InitData(BuildableEntry _buildableEntry)
    {
        EnsureUI();
        this.entry = _buildableEntry;
        Refresh();
    }

    public void InitEmpty()
    {
        EnsureUI();
        this.entry = null;
        if (txtStatus != null)
        {
            txtStatus.text = "BUILD";
            txtStatus.color = Color.white;
        }
        Refresh();
    }

    bool Built => entry != null && entry.health != null && !entry.health.death;

    void Refresh()
    {
        bool built = Built;
        if (cardFrame != null && frameBuilt != null) cardFrame.sprite = built ? frameBuilt : frameNormal;
        buildButton.gameObject.SetActive(!built);
        price.gameObject.SetActive(!built);
        if (!built && popupEngineerBuilder != null) txtPrice.text = popupEngineerBuilder.MetalCost(buildableType).ToString();
        bar.gameObject.SetActive(built);
        if (built) RefreshBar();
        RefreshAffordable(built);
    }

    void RefreshBar()
    {
        float v;
        if (entry.state == BuildableState.Building)
        {
            float total = BuildTime(entry);
            v = total > 0f ? 1f - entry.timeBuildingRemain / total : 1f;
            v = Mathf.Clamp01(v);
            barFillImage.color = ProgressColor;
            txtBar.text = Mathf.FloorToInt(v * 100f) + "%";
        }
        else
        {
            int hp = entry.health.currentHealth, max = entry.health.maxHealth;
            v = max > 0 ? Mathf.Clamp01(hp / (float)max) : 0f;
            barFillImage.color = HealthColor;
            txtBar.text = hp + "/" + max;
        }
        barFill.anchorMax = new Vector2(v, 1f);
        barFillImage.enabled = v > 0.03f;
    }

    static float BuildTime(BuildableEntry e)
    {
        var lv = e.ReferenceLevels;
        if (lv == null || lv.Length == 0) return 1f;
        return lv[Mathf.Clamp(e.levelBuilding, 0, lv.Length - 1)]._buildTime;
    }

    /// <summary>Grayscale card when this building is not built yet and the Engineer lacks the metal for it.</summary>
    void RefreshAffordable(bool built)
    {
        bool gray = !built && popupEngineerBuilder != null && !popupEngineerBuilder.CanAfford(buildableType);
        // The whole card (frame, icon, button) turns gray: the teleporter icons are gray already, a gray icon alone did not show
        var group = UIGrayscaleGroup.Of(Card.gameObject);
        if (group.IsGray != gray || !initedGray) group.SetGray(gray);
        initedGray = true;
    }
    bool initedGray;

    // Metal, health and build progress change while the popup is open
    private void Update()
    {
        if (!uiReady) return;
        bool built = Built;
        if (built != bar.gameObject.activeSelf) Refresh();
        else
        {
            if (built) RefreshBar();
            RefreshAffordable(built);
        }
    }

    public void OnSelectClick()
    {
        if (Built) return;
        popupEngineerBuilder.SelectBuildableType(this.buildableType);
    }
}
