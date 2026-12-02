using TMPro;
using UnityEngine;
using UnityEngine.UI;

/// <summary>
/// One IAP pack on a banner (under PopupTicketNotEnough): pack name, its contents as icons, the price button.
/// The pack is the first available one of Title Data "ticket_offer_packs" (PackOffer.FirstAvailable); no pack = hidden.
/// </summary>
public class UIPackBanner : MonoBehaviour
{
    public TMP_Text txtPackName;
    [Tooltip("Holds the UIPackElementItem icons (CreateListItem template = its first child)")]
    public Transform itemContainer;
    public TMP_Text txtPrice;
    public Button buyBtn;
    [Tooltip("Icons shown at most; the rest of the pack is summed up as '+N'")]
    public int maxElements = 6;
    [Tooltip("'+N' label after the icons when the pack holds more than maxElements things (outside itemContainer)")]
    public TMP_Text txtMore;

    private ItemConfig pack;

    public ItemConfig Pack => pack;

    private void Awake()
    {
        if (buyBtn) buyBtn.onClick.AddListener(() => UIPackItem.Buy(pack));
    }

    private void OnEnable()
    {
        // the localized price may arrive after the banner was filled
        if (pack != null && txtPrice) txtPrice.text = UIPackItem.PriceText(pack);
    }

    /// <summary>Shows the first available pack of the list; returns false (and hides the banner) when there is none.</summary>
    public bool Show(System.Collections.Generic.IList<ItemId> packIds)
    {
        pack = PackOffer.FirstAvailable(packIds);
        gameObject.SetActive(pack != null);
        if (pack == null) return false;

        var packData = pack.itemProperties.packData;
        if (txtPackName) txtPackName.text = pack.catalogItem.DisplayName;
        if (txtPrice) txtPrice.text = UIPackItem.PriceText(pack);

        int index = 0, total = 0;
        if (packData.currncies != null)
            foreach (var currency in packData.currncies)
            {
                total++;
                if (index >= maxElements) continue;
                GUIManager.instan.CreateListItem<UIPackElementItem>(itemContainer, index++).SetCurrencyData(currency);
            }
        if (packData.itemDatas != null)
            foreach (var itemData in packData.itemDatas)
            {
                total++;
                if (index >= maxElements) continue;
                GUIManager.instan.CreateListItem<UIPackElementItem>(itemContainer, index++).SetItemData(itemData);
            }
        GUIManager.instan.CleanListItem(itemContainer, index);

        if (txtMore)
        {
            txtMore.gameObject.SetActive(total > index);
            txtMore.text = "+" + (total - index);
        }
        return true;
    }
}
