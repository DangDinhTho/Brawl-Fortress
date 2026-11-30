using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class UICraftingItem : MonoBehaviour
{
    public Image icon;
    public Text txtName;

    [HideInInspector]
    public ItemConfig itemConfig;
    public PopupCrafting popupCrafting;

    public void SetItem(ItemConfig itemConfig)
    {
        this.itemConfig = itemConfig;
        icon.sprite = GUIManager.instan.GetItemIcon(itemConfig.itemId);
        txtName.text = itemConfig.catalogItem.DisplayName;
    }


    public void OnClickItem()
    {
        popupCrafting.OnSelectItem(itemConfig.itemId);
        // the highlight ring goes on top of the square card, centred (SetParent without keeping the world scale)
        var h = popupCrafting.highlight;
        h.gameObject.SetActive(true);
        h.SetParent(transform, false);
        h.localPosition = Vector3.zero;
        h.SetAsLastSibling();
    }
}