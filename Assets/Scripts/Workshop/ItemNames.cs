using System;
using System.Collections.Generic;
using UnityEngine;

/// <summary>
/// Display names of workshop items (cosmetics, taunts, weapons), Dec 2026: the items were renamed away from the TF2
/// names that the PlayFab catalog DisplayName still holds. Resources/ItemNames.csv = ItemId,OldName,NewName
/// (OldName = the catalog name, kept as the old -> new mapping). Items not in the table keep the catalog name.
/// </summary>
public static class ItemNames
{
    static Dictionary<string, string> names;

    static void Load()
    {
        names = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        var asset = Resources.Load<TextAsset>("ItemNames");
        if (asset == null) return;
        var lines = asset.text.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
        for (int i = 1; i < lines.Length; i++)
        {
            var c = lines[i].Split(',');
            if (c.Length >= 3 && c[0].Length > 0 && c[2].Trim().Length > 0) names[c[0].Trim()] = c[2].Trim();
        }
    }

    /// <summary>New display name of the item, or <paramref name="fallback"/> when it has none.</summary>
    public static string Of(string itemId, string fallback = null)
    {
        if (names == null) Load();
        if (itemId != null && names.TryGetValue(itemId, out var n)) return n;
        return fallback ?? itemId;
    }

    public static string Of(ItemId itemId, string fallback = null) => Of(itemId.ToString(), fallback);
}
