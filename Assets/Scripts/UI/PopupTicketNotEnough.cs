using System;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// "Not enough tickets" popup used only by TicketAds.Offer (PopupConfirm stays untouched for its other callers).
/// Close (X) in the top-right corner, two choices at the bottom: watch a video for tickets / open the store.
/// Under the popup a banner offers one IAP pack (Title Data "ticket_offer_packs", first available one; default Gold Pack).
/// args: [0] int tickets needed, [1] Action watch video (null = hide that button), [2] Action open store,
/// [3] int tickets one video gives (default 1), [4] Map the tickets are for, [5] Action called when a purchase made
/// while the popup is open gives enough tickets for that map (the popup then closes).
/// </summary>
public class PopupTicketNotEnough : PopupBase
{
    public Text txtContent;
    public Button closeBtn;
    public Button watchAdBtn;
    public TMP_Text txtWatchAd;
    public Button storeBtn;
    public TMP_Text txtStore;
    [Tooltip("x position of each button when both are shown; a single button is centred")]
    public float buttonSpacingX = 135f;

    [Header("Ticket")]
    [Tooltip("Ticket icon of the popup")]
    public Image ticketIcon;
    [Tooltip("'x3' on the ticket icon: tickets needed")]
    public TMP_Text txtTicketNeed;

    [Header("Pack banner")]
    public UIPackBanner packBanner;
    [Tooltip("The popup frame, moved up by panelShiftY while the banner shows under it")]
    public RectTransform panel;
    public float panelShiftY = 95f;

    private Action onWatchAd;
    private Action onStore;
    private Action onGranted;
    private Map map;
    private bool hasMap;
    private float panelBaseY;
    private bool panelBaseRead;

    private void Awake()
    {
        if (closeBtn) closeBtn.onClick.AddListener(Dismiss);
        if (watchAdBtn) watchAdBtn.onClick.AddListener(() => Choose(onWatchAd));
        if (storeBtn) storeBtn.onClick.AddListener(() => Choose(onStore));
    }

    private void OnEnable() => GameManager.OnInventoryUpdated += OnInventoryUpdated;
    private void OnDisable() => GameManager.OnInventoryUpdated -= OnInventoryUpdated;

    public override void OnCreate(params object[] args)
    {
        base.OnCreate(args);
        int amount = args.Length > 0 && args[0] is int a ? Mathf.Max(1, a) : 1;
        int adReward = args.Length > 3 && args[3] is int r ? Mathf.Max(1, r) : 1;
        onWatchAd = args.Length > 1 ? args[1] as Action : null;
        onStore = args.Length > 2 ? args[2] as Action : null;
        hasMap = args.Length > 4 && args[4] is Map;
        map = hasMap ? (Map)args[4] : default;
        onGranted = args.Length > 5 ? args[5] as Action : null;

        if (txtContent) txtContent.text = LocalizationManager.Localize("ticket_not_enough_msg", amount);
        if (txtWatchAd) txtWatchAd.text = LocalizationManager.Localize("ticket_watch_ad_btn", adReward);
        if (txtStore) txtStore.text = LocalizationManager.Localize("shop");
        if (ticketIcon) ticketIcon.sprite = TicketPrice.Icon(hasMap ? map : (Map?)null);
        if (txtTicketNeed) txtTicketNeed.text = "x" + amount;

        bool showAd = onWatchAd != null;
        if (watchAdBtn) watchAdBtn.gameObject.SetActive(showAd);
        if (storeBtn)
        {
            var rt = (RectTransform)storeBtn.transform;
            rt.anchoredPosition = new Vector2(showAd ? buttonSpacingX : 0f, rt.anchoredPosition.y);
        }
        if (watchAdBtn)
        {
            var rt = (RectTransform)watchAdBtn.transform;
            rt.anchoredPosition = new Vector2(-buttonSpacingX, rt.anchoredPosition.y);
        }
        RefreshBanner();
    }

    /// <summary>Banner with the first available pack of "ticket_offer_packs"; the frame moves up to make room for it.</summary>
    void RefreshBanner()
    {
        bool shown = packBanner != null && packBanner.Show(ConfigManager.ticketOfferPacks);
        if (panel == null) return;
        if (!panelBaseRead) { panelBaseY = panel.anchoredPosition.y; panelBaseRead = true; }
        panel.anchoredPosition = new Vector2(panel.anchoredPosition.x, panelBaseY + (shown ? panelShiftY : 0f));
    }

    /// <summary>A pack was bought (or tickets came another way) while the popup is open: close it when the map is now
    /// affordable, else offer the next pack (a once-only pack is gone once bought).</summary>
    void OnInventoryUpdated()
    {
        if (this == null || !gameObject.activeInHierarchy) return;
        if (hasMap && ConfigManager.CheckSelectMap(map))
        {
            var granted = onGranted;
            Dismiss();
            granted?.Invoke();
            return;
        }
        RefreshBanner();
    }

    private void Choose(Action action)
    {
        Dismiss();
        action?.Invoke();
    }
}
