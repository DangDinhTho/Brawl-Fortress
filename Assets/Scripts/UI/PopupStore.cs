using System;
using UnityEngine;

public class PopupStore : PopupBase
{
    public Transform packContainer;
    public override void OnCreate(params object[] args)
    {
        base.OnCreate(args);
        InitPacks();
    }

    public void InitPacks()
    {
        var packConfigs = ConfigManager.GetItemConfigs(ItemType.Pack);
        int index = 0;
        foreach (var packConfig in packConfigs)
        {
            // no CustomData, expired, or a once-only pack already bought (CustomData "once", first purchase pack)
            if (!PackOffer.IsAvailable(packConfig)) continue;

            var uiPackItem = GUIManager.instan.CreateListItem<UIPackItem>(packContainer, index);
            uiPackItem.SetData(packConfig);
            index++;
        }

        GUIManager.instan.CleanListItem(packContainer, index);
    }
}
