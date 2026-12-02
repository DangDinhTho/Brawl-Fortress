using System;
using System.Collections.Generic;
using System.Globalization;
using Newtonsoft.Json.Linq;
using UnityEngine;

/// <summary>
/// The event IAP offer (PopupEventPack): one pack (default brawl_valley_pack_season) sold at most ONCE per event.
/// Events come from Title Data key "event_pack": one object or a list of objects
///   {"id": "Xmas", "name": "Merry Christmas", "start": "2026-12-02T00:00:00+07:00", "end": "2026-12-26T23:59:59+07:00"}
/// optional: "pack" (catalog ItemId, default brawl_valley_pack_season), "discount" (percent shown on the tag, default 50),
/// "art" (picture name in Resources/Events, default: picked from the id).
/// start / end: an ISO date (with a time zone; without one it is UTC; a date with no time = the whole day for "end")
/// or unix seconds. The running event = the first one with start &lt;= now &lt; end.
/// "Bought in this event" = an inventory instance of the pack bought between start and end (PlayFab PurchaseDate), or
/// the purchase recorded on this device for (id, start). So the same id next year (new dates) can be bought again.
/// While an event runs and the pack is bought, it is gone from the popup, the store and the ticket banner; outside an
/// event the pack is not sold at all.
/// </summary>
public static class EventPack
{
    public const ItemId DefaultPack = ItemId.brawl_valley_pack_season;

    public class EventInfo
    {
        public string id;
        public string name;
        public DateTimeOffset start, end;
        public ItemId pack = DefaultPack;
        public float discount = 50f;
        public string art;

        /// <summary>One run of the event (the same id comes back next year with other dates).</summary>
        public string RunKey => id + "|" + start.ToUnixTimeSeconds();
        public bool IsRunning(DateTimeOffset now) => now >= start && now < end;
        public TimeSpan Remaining => end - Now;
    }

    /// <summary>Title Data "event_pack" (default: Xmas, until the end of 26 Dec 2026, Vietnam time).</summary>
    public static List<EventInfo> events = DefaultEvents();

    /// <summary>Title Data "event_pack_every_matches": the popup opens again after this many returns to Home from a
    /// match (0 = only when the game is opened). Default 3.</summary>
    public static int everyMatches = 3;

    static List<EventInfo> DefaultEvents() => new List<EventInfo>
    {
        new EventInfo
        {
            id = "Xmas", name = "event_xmas",
            start = new DateTimeOffset(2026, 12, 2, 0, 0, 0, TimeSpan.FromHours(7)),
            end = new DateTimeOffset(2026, 12, 27, 0, 0, 0, TimeSpan.FromHours(7)),
        }
    };

    /// <summary>Device clock (UTC). A wrong clock only moves when the offer shows; "bought" is checked against the
    /// server's PurchaseDate.</summary>
    public static DateTimeOffset Now => DateTimeOffset.UtcNow;

    public static EventInfo Current
    {
        get
        {
            var now = Now;
            if (events != null)
                foreach (var e in events)
                    if (e != null && e.IsRunning(now)) return e;
            return null;
        }
    }

    /// <summary>The pack is sold only through an event (the default season pack, or a pack named by an event).</summary>
    public static bool IsEventPack(ItemId id)
    {
        if (id == DefaultPack) return true;
        if (events != null) foreach (var e in events) if (e != null && e.pack == id) return true;
        return false;
    }

    /// <summary>The running event that sells this pack, or null.</summary>
    public static EventInfo EventOf(ItemId id)
    {
        var e = Current;
        return e != null && e.pack == id ? e : null;
    }

    public static bool BoughtIn(EventInfo e)
    {
        if (e == null) return false;
        if (LocalBought().Contains(e.RunKey)) return true;
        var user = GameManager.instan != null ? GameManager.instan.userData : null;
        if (user == null) return false;
        foreach (var item in user.GetUserItems(e.pack))
        {
            var date = item.itemInstance != null ? item.itemInstance.PurchaseDate : null;
            if (date == null) continue;
            var bought = new DateTimeOffset(DateTime.SpecifyKind(date.Value, DateTimeKind.Utc));
            if (bought >= e.start && bought < e.end) return true;
        }
        return false;
    }

    /// <summary>The pack config when the event pack can be bought now (event running, in the catalog, not bought).</summary>
    public static ItemConfig Offer()
    {
        var e = Current;
        if (e == null || BoughtIn(e)) return null;
        var config = ConfigManager.GetItemConfig(e.pack);
        if (config == null || config.slot != ItemType.Pack || config.catalogItem == null || config.itemProperties?.packData == null) return null;
        return config;
    }

    /// <summary>PackOffer.IsAvailable for an event pack: only its own event, once.</summary>
    public static bool CanBuy(ItemId id)
    {
        var e = EventOf(id);
        return e != null && !BoughtIn(e);
    }

    /// <summary>The pack was bought (IAPManager, after BuyPack): remember it at once (the inventory follows).</summary>
    public static void OnPackBought(ItemId id)
    {
        var e = EventOf(id);
        if (e == null) return;
        var list = LocalBought();
        if (!list.Contains(e.RunKey)) list.Add(e.RunKey);
        try { PlayerPrefs.SetString(PrefKey, string.Join("\n", list)); PlayerPrefs.Save(); } catch { }
    }

    const string PrefKey = "event_pack_bought";
    static List<string> LocalBought()
    {
        string s = PlayerPrefs.GetString(PrefKey, "");
        return new List<string>(s.Split(new[] { '\n' }, StringSplitOptions.RemoveEmptyEntries));
    }

    // ------------------------------------------------------------------ when to show the popup

    static bool launchHandled;
    static int returnsSinceShown;

    /// <summary>Called once per Home visit: true when the popup should open (the first Home of the session = the game
    /// was opened, then every `everyMatches` returns from a match).</summary>
    public static bool ShouldShowOnHome()
    {
        bool launch = !launchHandled;
        launchHandled = true;
        if (!launch) returnsSinceShown++;
        if (!ConfigManager.iap || Offer() == null) return false;
        if (launch || (everyMatches > 0 && returnsSinceShown >= everyMatches))
        {
            returnsSinceShown = 0;
            return true;
        }
        return false;
    }

    // ------------------------------------------------------------------ art

    /// <summary>Pictures in Resources/Events, matched by the event id (or "art"), ignoring case, spaces, '_' and
    /// '-': "xmas_2026", "Christmas", "new-year" all work.</summary>
    static readonly string[][] ArtNames =
    {
        new[] { "Xmas", "xmas", "christmas", "noel" },
        new[] { "NewYear", "newyear", "tet", "lunar" },
        new[] { "Halloween", "halloween" },
        new[] { "Thanksgiving", "thanksgiving" },
        new[] { "Summer", "summer" },
    };

    public static Sprite Art(EventInfo e)
    {
        if (e == null) return null;
        if (!string.IsNullOrEmpty(e.art))
        {
            var s = Resources.Load<Sprite>("Events/" + e.art);
            if (s != null) return s;
        }
        string key = Normalize(!string.IsNullOrEmpty(e.art) ? e.art : e.id);
        foreach (var names in ArtNames)
            for (int i = 1; i < names.Length; i++)
                if (key.Contains(names[i])) return Resources.Load<Sprite>("Events/" + names[0]);
        return Resources.Load<Sprite>("Events/" + e.id) ?? Resources.Load<Sprite>("Events/Xmas");
    }

    static string Normalize(string s)
    {
        if (string.IsNullOrEmpty(s)) return "";
        var sb = new System.Text.StringBuilder();
        foreach (char c in s.ToLowerInvariant()) if (char.IsLetterOrDigit(c)) sb.Append(c);
        return sb.ToString();
    }

    // ------------------------------------------------------------------ Title Data

    /// <summary>Reads Title Data "event_pack" (object or list); a missing key keeps the default event, a bad entry is
    /// skipped with a log.</summary>
    public static void Parse(string json)
    {
        if (string.IsNullOrWhiteSpace(json)) return;
        JToken root;
        try
        {
            // dates stay strings: ReadTime keeps their time zone and the "whole day" rule
            using (var reader = new Newtonsoft.Json.JsonTextReader(new System.IO.StringReader(json)) { DateParseHandling = Newtonsoft.Json.DateParseHandling.None })
                root = JToken.ReadFrom(reader);
        }
        catch (Exception ex) { Debug.LogError("TitleData 'event_pack' parse error: " + ex.Message); return; }
        var list = new List<EventInfo>();
        if (root is JArray arr) { foreach (var t in arr) Add(t as JObject, list); }
        else Add(root as JObject, list);
        events = list;
        Debug.Log($"[EventPack] {list.Count} event(s); running: {Current?.id ?? "none"}");
    }

    static void Add(JObject o, List<EventInfo> list)
    {
        if (o == null) return;
        var e = new EventInfo
        {
            id = (string)o["id"],
            name = (string)o["name"],
            art = (string)o["art"],
        };
        if (string.IsNullOrEmpty(e.id)) { Debug.LogWarning("TitleData 'event_pack': an event without id skipped"); return; }
        if (string.IsNullOrEmpty(e.name)) e.name = e.id;
        if (!ReadTime(o["start"], false, out e.start) || !ReadTime(o["end"], true, out e.end) || e.end <= e.start)
        {
            Debug.LogWarning($"TitleData 'event_pack': event '{e.id}' has no valid start / end, skipped");
            return;
        }
        var pack = (string)o["pack"];
        if (!string.IsNullOrEmpty(pack))
        {
            if (Enum.TryParse(pack.Trim(), true, out ItemId id) && Enum.IsDefined(typeof(ItemId), id)) e.pack = id;
            else Debug.LogWarning($"TitleData 'event_pack': unknown pack '{pack}', using {DefaultPack}");
        }
        var discount = o["discount"];
        if (discount != null && float.TryParse(discount.ToString(), NumberStyles.Float, CultureInfo.InvariantCulture, out var d) && d > 0f && d < 100f)
            e.discount = d;
        list.Add(e);
    }

    static bool ReadTime(JToken t, bool isEnd, out DateTimeOffset value)
    {
        value = default;
        if (t == null || t.Type == JTokenType.Null) return false;
        if (t.Type == JTokenType.Integer || t.Type == JTokenType.Float)
        {
            value = DateTimeOffset.FromUnixTimeSeconds((long)t);
            return true;
        }
        if (t.Type == JTokenType.Date)
        {
            var dt = (DateTime)t;
            value = new DateTimeOffset(dt.Kind == DateTimeKind.Unspecified ? DateTime.SpecifyKind(dt, DateTimeKind.Utc) : dt);
            return true;
        }
        string s = t.ToString().Trim();
        if (long.TryParse(s, out var unix)) { value = DateTimeOffset.FromUnixTimeSeconds(unix); return true; }
        if (!DateTimeOffset.TryParse(s, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal | DateTimeStyles.AdjustToUniversal, out value))
            return false;
        // "2026-12-26" as an end = until the end of that day
        if (isEnd && s.Length <= 10) value = value.AddDays(1);
        return true;
    }
}
