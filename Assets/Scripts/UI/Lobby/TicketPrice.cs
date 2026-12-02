using System;
using UnityEngine;

/// <summary>Ticket icon and the "use x tickets to play?" confirmation shared by the map cards and PopupSelectMap.</summary>
public static class TicketPrice
{
    /// <summary>Icon of the ticket that pays for this map (same pick as the server: map tag, AllMaps, any),
    /// else hale_ticket (the only ticket item today).</summary>
    public static Sprite Icon(Map? map, int cost = 1)
    {
        ItemId id = ItemId.hale_ticket;
        var user = GameManager.instan != null ? GameManager.instan.userData : null;
        if (map.HasValue && user != null)
        {
            var owned = user.GetAnyStickerWithMap(map.Value, Mathf.Max(1, cost));
            if (owned != null) id = owned.itemId;
        }
        return GUIManager.instan != null ? GUIManager.instan.GetItemIcon(id) : null;
    }

    /// <summary>PopupConfirm "Use {0} tickets to join?" with the ticket icon and "x{cost}" on it.</summary>
    public static PopupConfirm Confirm(Map map, int cost, Action onConfirm)
    {
        return GUIManager.instan.CreatePopup<PopupConfirm>(
            string.Format(LocalizationManager.Localize("using_ticket_confirm"), cost), onConfirm,
            Icon(map, cost), null, null, null, "x" + cost);
    }
}
