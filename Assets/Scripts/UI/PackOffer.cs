using System;
using System.Collections.Generic;

/// <summary>Which IAP packs can be offered right now (store list and the banner under PopupTicketNotEnough).</summary>
public static class PackOffer
{
    /// <summary>The pack can be bought only once: catalog CustomData "once": true, or the first purchase pack.</summary>
    public static bool IsOnce(ItemConfig config)
    {
        if (config == null) return false;
        if (config.itemId == ItemId.brawl_valley_pack_first_purchase) return true;
        var packData = config.itemProperties?.packData;
        return packData != null && packData.once;
    }

    /// <summary>A pack in the catalog with CustomData packData, not expired, and not a once-only pack the player owns.
    /// (Every bought pack lands in the inventory, so owning a normal pack does not take it off the offer.)</summary>
    public static bool IsAvailable(ItemConfig config)
    {
        if (config == null || config.slot != ItemType.Pack || config.catalogItem == null) return false;
        var packData = config.itemProperties?.packData;
        if (packData == null) return false;
        if (packData.expirationDate > 0 && packData.expirationDate <= DateTimeOffset.UtcNow.ToUnixTimeSeconds()) return false;
        // event pack (season pack): sold only while its event runs, once per event (EventPack)
        if (EventPack.IsEventPack(config.itemId)) return EventPack.CanBuy(config.itemId);
        if (IsOnce(config))
        {
            var user = GameManager.instan != null ? GameManager.instan.userData : null;
            if (user != null && user.GetUserItem(config.itemId) != null) return false;
        }
        return true;
    }

    /// <summary>The first available pack of the list (Title Data "ticket_offer_packs"), or null.</summary>
    public static ItemConfig FirstAvailable(IList<ItemId> ids)
    {
        if (ids == null) return null;
        foreach (var id in ids)
        {
            var config = ConfigManager.GetItemConfig(id);
            if (IsAvailable(config)) return config;
        }
        return null;
    }
}
