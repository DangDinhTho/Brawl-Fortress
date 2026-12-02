using Assets.SimpleLocalization;
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class UITauntItemButton : MonoBehaviour
{
    public Image icon;
    public Text txtTauntName;
    private Taunt taunt;
    private ItemId itemId;
    private TauntConfig config;
    private PopupTaunts popupTaunts;
    private bool usable = true;

    public void Init(UserItem _taunt, PopupTaunts _popupTaunts)
    {
        this.itemId = _taunt.itemId;
        this.taunt = ConfigManager.GetTauntFromItemId(_taunt.itemId);
        this.popupTaunts = _popupTaunts;
        config = ConfigManager.GetTauntConfig(taunt);
        icon.sprite = GUIManager.instan.GetItemIcon(_taunt.itemId);
        txtTauntName.text = ItemNames.Of(_taunt.itemId, _taunt.itemInstance.DisplayName);
        RefreshUsable();
    }

    /// <summary>Greys the button out when the taunt belongs to other classes than the local player's.</summary>
    public void RefreshUsable()
    {
        var player = ArenaManager.Instance != null ? ArenaManager.Instance.mainPlayer : null;
        usable = player == null || CanUse(itemId, taunt, player.tF2Class);
        SetGrey(!usable);
    }

    /// <summary>Grayscale icon / tile (UIGrayscaleGroup), the name keeps its colour.</summary>
    public void SetGrey(bool grey) => UIGrayscaleGroup.Of(gameObject).SetGray(grey);

    public void ClickTauntInMatch()
    {
        if (!usable)
        {
            Toast.Show(string.Format(LocalizationManager.Localize("taunt_wrong_class"), ClassNames(itemId, taunt)),
                txtTauntName != null ? txtTauntName.font : null);
            return;
        }

        ArenaManager.Instance.mainPlayer.FPSPlayer.PlayTaunt(taunt);
        if (popupTaunts)
        {
            popupTaunts.Dismiss();
        }
    }

    /// <summary>Classes that may play this taunt: the catalog item's class tags (as in the Workshop), else the class
    /// prefix of the taunt name ("demoman_..."). Empty = every class ("taunt_..." all-class taunts).</summary>
    public static List<TF2Class> ClassesOf(ItemId itemId, Taunt taunt)
    {
        var list = new List<TF2Class>();
        var cfg = ConfigManager.GetItemConfig(itemId);
        if (cfg != null && cfg.tf2Classes != null)
            foreach (var c in cfg.tf2Classes)
                if (c > TF2Class.None && c < TF2Class.END_CHARACTER && !list.Contains(c)) list.Add(c);
        if (list.Count > 0) return list;

        string name = taunt.ToString();
        int cut = name.IndexOf('_');
        if (cut > 0 && Enum.TryParse(name.Substring(0, cut), out TF2Class prefix)
            && prefix > TF2Class.None && prefix < TF2Class.END_CHARACTER)
            list.Add(prefix);
        return list;
    }

    public static bool CanUse(ItemId itemId, Taunt taunt, TF2Class playerClass)
    {
        var classes = ClassesOf(itemId, taunt);
        return classes.Count == 0 || classes.Contains(playerClass);
    }

    static string ClassNames(ItemId itemId, Taunt taunt)
    {
        var classes = ClassesOf(itemId, taunt);
        var names = new List<string>();
        foreach (var c in classes) names.Add(LocalizationManager.Localize(c.ToString()));
        return string.Join(" / ", names);
    }
}
